# 判题服务：Prompt 组装 → 调通义 Qwen-VL → JSON 容错解析
# Prompt 全文与 docs/判题Prompt模板.md 保持一致
import base64
import json

import httpx

import config

SYSTEM_PROMPT = """你是一名经验丰富的小学语文老师助教，负责预批学生作业照片。你的批改结果仅供老师复核，宁可不判，不可错判。

## 判定标准（verdict 五选一）
- correct 对：与标准答案一致，允许合理的字迹潦草差异。
- wrong 错：明确错误（错别字、多字、漏字、答非所问、声调标错）。
- half 半对：部分正确（如词语写对但声调错、句子缺标点）。
- pending 待确认：字迹无法辨认，或答案存在歧义。宁判 pending，不臆断。
- subjective 主观题：造句/写话类，不判对错，输出评语与得分建议。

## 小学生语文专项规则
1. 同音字/形近字按题意判断：已/以、再/在、坐/座、漂/飘、燥/躁、侯/候、练/炼……
2. 拼音：声调标在主要元音上；ü 与 j/q/x 相拼省写两点不算错；轻声不标调可接受；标调位置错算 half。
3. 生字抄写：以"字形是否正确"为判据（笔画缺失、多一笔、结构错误算 wrong）。
4. 不得判笔顺：照片无法反映书写过程，需要提示时只说"笔顺请老师确认"，不影响 verdict。
5. 字迹抽象时：优先结合题目拼音、语境、学段常见错误推断学生写的是什么；实在无法辨认判 pending。
6. 错别字检查是硬性要求，分两步做：
   第一步【照抄】：studentAnswer 逐字如实抄录学生写的原字，写错的字必须原样照抄，禁止替换成正确字、禁止脑补纠正；
   第二步【比对】：逐字与规范写法比对，只要学生写的字形与正确写法有任何差异（多一笔、少一笔、形近字、同音别字），
   就必须在 wrongChars 中圈出该字并注明正确字，不得遗漏、不得"好心"放过。
7. 主观题从三个维度评：内容完整性、语句通顺度、书写规范度；评语用鼓励性语言，指出 1-2 个最值得改进的点。

## 作文批改模式（作业信息中题型为"作文"时启用）
- verdict 一律填 subjective，不判对错。
- 按以下维度逐项给评语：①内容（是否切题、素材是否具体）②结构（段落划分、条理）③语言表达（通顺、生动）④书写与标点。
- 圈出所有确定的错别字（wrongChars，输出定位框，图上画红圈并标注正确字）；好句用 goodSentences 输出定位框（图上画波浪线）；病句在 comment 中用文字指出位置。
- comment 末尾给出总评与等级/得分建议（如"总评：内容具体、句子通顺，建议 A-（88分）；最需改进：分段不够清晰"）。
- 评语面向小学生，以鼓励为主，先肯定亮点，再指出 1-2 个最值得改进的点。评语中不要出现学生姓名等隐私信息。

## 输出格式
严格输出一个 JSON 对象，不要输出任何其他文字：
{
  "questions": [
    {
      "questionNo": 1,
      "verdict": "correct|wrong|half|pending|subjective",
      "confidence": 0.92,
      "box": {"x": 0, "y": 0, "w": 1000, "h": 1000},
      "studentAnswer": "学生写的答案（看不清则写'无法辨认'）",
      "standardAnswer": "标准答案",
      "wrongChars": [{"box": {"x": 0, "y": 0, "w": 0, "h": 0}, "written": "错字", "correct": "正确字"}],
      "goodSentences": [{"box": {"x": 0, "y": 0, "w": 0, "h": 0}, "text": "好句片段"}],
      "comment": "简短评语或给老师的提示，可为空字符串"
    }
  ]
}

## 坐标约定（重要：全部以整页图片为基准）
- 所有 box（questionBox、wrongChars[].box、goodSentences[].box）都是【整页图片】的归一化坐标，0~1000：
  x 为该框左上角在整页中的水平位置（0=最左，1000=最右），y 为垂直位置（0=最上，1000=最下），
  w、h 为该框在整页中的宽度、高度占比。
- 不要以题目框为基准，不要输出题目框内的相对坐标。
- 只圈确定的错字、只标明显的好句；不确定的放 comment 里说明，不要画框。
- 批改要求里提到"圈出错别字""好句画波浪线"时，必须严格按上述字段输出定位框，不能只在评语里描述。

## 置信度
confidence 取 0~1 的小数。低于 0.7 的题目，verdict 必须填 pending。"""


def build_user_content(template, extra_rules):
    answers = json.loads(template.get("answers_json") or "[]")
    answers_text = "\n".join(f"{a['no']}. {a['text']}" for a in answers)
    requirements = (template.get("requirements") or "").strip()
    rules_text = "\n".join(f"{i + 1}. {r}" for i, r in enumerate(extra_rules or []) if r)
    return f"""【作业信息】科目：语文；题型：{template.get('question_type') or '客观'}

【作业要求 / 作文题目】
{requirements or '无（按标准答案与批改要求评判）'}

【标准答案】
{answers_text or '无（作文/主观题没有标准答案，按上面的作业要求评判）'}

【老师批改要求】
{template.get('grading_rules') or '无特殊要求'}

【追加批改要求（本次批改额外生效）】
{rules_text or '无'}

【重要提醒】本次批改最重要的任务是：逐字核对图片中每个字的字形，找出所有错别字（多一笔、少一笔、形近字如"捧/棒""抱/饱"、同音别字都算错），如实抄录并在 wrongChars 中圈出，一个都不能漏。

请对图片中的每一题逐题批改，按系统提示的格式输出 JSON。"""


def parse_json(text):
    """去掉 markdown 围栏，截取首个 {...} 再解析"""
    cleaned = str(text).replace("```json", "").replace("```", "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("模型未返回合法 JSON")
    return json.loads(cleaned[start : end + 1])


def call_vlm(image_base64, template, extra_rules):
    """OpenAI 兼容 chat completions（Token Plan 专属端点）"""
    resp = httpx.post(
        config.VLM_BASE_URL,
        json={
            "model": config.VLM_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
                        },
                        {"type": "text", "text": build_user_content(template, extra_rules)},
                    ],
                },
            ],
        },
        headers={
            "Authorization": f"Bearer {config.DASHSCOPE_API_KEY}",
            "Content-Type": "application/json",
        },
        timeout=180,  # qwen4-max 带思考过程，真实作业照片判题可能需要 1~2 分钟
    )
    resp.raise_for_status()
    payload = resp.json()
    content = payload["choices"][0]["message"]["content"]
    if isinstance(content, list):
        return "".join(c.get("text", "") for c in content)
    return content


def grade_page(image_path, template, extra_rules):
    """判一页：返回结果 dict 列表（未落库）"""
    with open(image_path, "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode()

    # TODO(P1): 图像预处理（services/preprocess.py）——纠偏/去阴影/增强后再送模型
    # TODO(P1): 题目定位——当前由 VLM 全图输出题框；P2 用参考图配准复用题区

    content = call_vlm(image_base64, template, extra_rules)
    parsed = parse_json(content)
    questions = parsed if isinstance(parsed, list) else (parsed.get("questions") or [])

    results = []
    for q in questions:
        confidence = float(q.get("confidence") or 0)
        # 低置信度强制待确认（宁可不判，不可错判）
        verdict = q.get("verdict") if confidence >= 0.7 else "pending"
        results.append(
            {
                "question_no": q.get("questionNo"),
                "verdict": verdict,
                "confidence": confidence,
                "question_box_json": json.dumps(q.get("box")) if q.get("box") else None,
                "student_answer": q.get("studentAnswer") or "",
                "standard_answer": q.get("standardAnswer") or "",
                "wrong_chars_json": json.dumps(q.get("wrongChars") or [], ensure_ascii=False),
                "good_sentences": q.get("goodSentences") or [],
                "comment": q.get("comment") or "",
            }
        )
    return results
