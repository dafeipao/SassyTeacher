# 单张批改（极简模式：上传一张改一张，无班级/花名册/批次）
# 异步模式：提交立即返回，后台线程判题，前端轮询 GET /api/records/{id} 拿结果
import json
import threading
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Body, File, Form, UploadFile

import config
import db
from services import grader

router = APIRouter(prefix="/api", tags=["grade"])


def _plain(q):
    """把落库格式转成前端友好的对象格式"""
    q = dict(q)
    q["wrongChars"] = json.loads(q.pop("wrong_chars_json") or "[]")
    q["goodSentences"] = q.pop("good_sentences", []) or []
    box = q.pop("question_box_json", None)
    q["questionBox"] = json.loads(box) if box else None
    return q


def _grade_job(record_id, image_path, tpl, rules):
    """后台线程：判题 → 更新记录状态"""
    try:
        results = grader.grade_page(image_path, tpl, rules)
        db.execute(
            "UPDATE grade_records SET questions_json=?, status='done', error='' WHERE id=?",
            (json.dumps(results, ensure_ascii=False), record_id),
        )
    except Exception as e:
        print(f"[grade] 判题失败 record={record_id}: {e}")
        db.execute(
            "UPDATE grade_records SET status='failed', error=? WHERE id=?",
            (str(e)[:500], record_id),
        )


@router.post("/grade")
async def grade_single(
    template_id: int = Form(...),
    file: UploadFile = File(...),
    extra_rules: str = Form("[]"),
):
    """上传一张作业照片，创建异步批改任务（立即返回，前端轮询拿结果）"""
    tpl = db.query_one("SELECT * FROM templates WHERE id=?", (template_id,))
    if not tpl:
        return {"code": 1, "message": "模板不存在"}
    try:
        rules = json.loads(extra_rules or "[]")
    except json.JSONDecodeError:
        rules = []

    # 保存照片
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    rel = Path("single") / f"{stamp}.jpg"
    abs_path = config.UPLOAD_DIR / rel
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(await file.read())

    record_id = db.execute(
        "INSERT INTO grade_records(template_id, image, questions_json, extra_rules_json, status) "
        "VALUES (?,?,?,?,'grading')",
        (template_id, str(rel), "[]", json.dumps(rules, ensure_ascii=False)),
    )
    threading.Thread(target=_grade_job, args=(record_id, abs_path, tpl, rules), daemon=True).start()
    return {"code": 0, "data": {"id": record_id, "status": "grading"}}


@router.get("/records/{record_id}")
def get_record(record_id: int):
    """轮询单个批改记录：grading=处理中，done=完成，failed=失败"""
    r = db.query_one("SELECT * FROM grade_records WHERE id=?", (record_id,))
    if not r:
        return {"code": 1, "message": "记录不存在"}
    r["questions"] = [_plain(q) for q in json.loads(r.pop("questions_json") or "[]")]
    r["extra_rules"] = json.loads(r.pop("extra_rules_json") or "[]")
    return {"code": 0, "data": r}


@router.get("/records")
def list_records(limit: int = 30):
    rows = db.query_all("SELECT * FROM grade_records ORDER BY id DESC LIMIT ?", (limit,))
    titles = {t["id"]: t["title"] for t in db.query_all("SELECT id, title FROM templates")}
    for r in rows:
        r["template_title"] = titles.get(r["template_id"], "")
        r["questions"] = [_plain(q) for q in json.loads(r.pop("questions_json") or "[]")]
        r["extra_rules"] = json.loads(r.pop("extra_rules_json") or "[]")
    return {"code": 0, "data": rows}


@router.patch("/records/{record_id}")
def update_record(record_id: int, questions: list = Body(...), extra_rules: list = Body(default=[])):
    """老师复核改判：整体更新该张的批改结果"""
    db.execute(
        "UPDATE grade_records SET questions_json=?, extra_rules_json=? WHERE id=?",
        (json.dumps(questions, ensure_ascii=False), json.dumps(extra_rules, ensure_ascii=False), record_id),
    )
    return {"code": 0, "data": None}
