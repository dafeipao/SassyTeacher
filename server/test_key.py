# 验证 API Key 与判题链路是否可用（Token Plan 订阅套餐）
# 用法：
#   conda run -n pigai python test_key.py          # 文本模型连通性（消耗极少量 Credits）
#   conda run -n pigai python test_key.py --vision # 附加视觉模型测试（qwen4-max）
import base64
import sys

# Windows 控制台默认 GBK，强制 UTF-8 输出避免打印 ✓ 等符号报错
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

import httpx

import config


def test_text():
    print(f"[1/2] 测试文本模型连通性（{config.TEXT_MODEL}）……")
    resp = httpx.post(
        config.TOKEN_PLAN_CHAT_URL,
        json={
            "model": config.TEXT_MODEL,
            "messages": [{"role": "user", "content": "只回复两个字：OK"}],
            "max_tokens": 10,
        },
        headers={"Authorization": f"Bearer {config.DASHSCOPE_API_KEY}"},
        timeout=30,
    )
    print("     HTTP", resp.status_code)
    data = resp.json()
    if resp.status_code == 200:
        print("     ✓ Key 有效，模型回复：", data["choices"][0]["message"]["content"])
        return True
    err = data.get("error") or data
    print("     ✗ 失败：", err)
    if resp.status_code == 401:
        print("     → Key 无效或已重置。请在千问AI平台「我的订阅 → Token Plan」页重新生成")
        print("       专属 Key（sk-sp- 开头），并替换 server/config.py 中的 DASHSCOPE_API_KEY。")
    return False


def test_vision():
    print(f"[2/2] 测试视觉模型判题链路（{config.VLM_MODEL}，发送一张空白小图）……")
    import cv2
    import numpy as np

    img = np.zeros((32, 32, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    if not ok:
        print("     ✗ 生成测试图失败")
        return False
    image_base64 = base64.b64encode(buf).decode()

    resp = httpx.post(
        config.VLM_BASE_URL,
        json={
            "model": config.VLM_MODEL,
            "messages": [
                {"role": "system", "content": "看到图片只回复两个字：OK"},
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}},
                        {"type": "text", "text": "看到了吗？"},
                    ],
                },
            ],
        },
        headers={"Authorization": f"Bearer {config.DASHSCOPE_API_KEY}"},
        timeout=60,
    )
    print("     HTTP", resp.status_code)
    data = resp.json()
    if resp.status_code == 200:
        content = data["choices"][0]["message"]["content"]
        print("     ✓ 视觉链路 OK，模型回复：", content)
        return True
    print("     ✗ 失败：", data.get("error") or data)
    return False


if __name__ == "__main__":
    if not config.DASHSCOPE_API_KEY:
        print("请先在 server/config.py 填入 Token Plan 专属 Key（sk-sp- 开头）")
        sys.exit(1)
    ok_text = test_text()
    ok_vision = True
    if "--vision" in sys.argv:
        ok_vision = test_vision()
    print()
    print("结论：", "全部通过，可以开始批改 ✅" if (ok_text and ok_vision) else "有失败项，请按上面提示处理 ❌")
    sys.exit(0 if (ok_text and ok_vision) else 1)
