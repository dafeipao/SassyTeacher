# 批次 / 会话（拍照分拣：照片按"当前学生"归组）
import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Body, File, Form, UploadFile

import config
import db

router = APIRouter(prefix="/api/batches", tags=["batches"])


@router.post("")
def create_batch(template_id: int = Body(...), class_id: int = Body(...), title: str = Body("")):
    tpl = db.query_one("SELECT * FROM templates WHERE id=?", (template_id,))
    if not tpl:
        return {"code": 1, "message": "模板不存在"}
    batch_id = db.execute(
        "INSERT INTO batches(template_id, template_version, class_id, title) VALUES (?,?,?,?)",
        (template_id, tpl["version"], class_id, title or tpl["title"]),
    )
    return {"code": 0, "data": {"id": batch_id}}


@router.post("/{batch_id}/sessions")
async def add_session_pages(
    batch_id: int,
    student_id: int = Form(...),
    files: list[UploadFile] = File(...),
):
    """上传该生若干页照片：自动建/追加会话，照片存 uploads/batches/{batch_id}/{student_id}/"""
    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not batch:
        return {"code": 1, "message": "批次不存在"}

    rel_dir = Path("batches") / str(batch_id) / str(student_id)
    abs_dir = config.UPLOAD_DIR / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)

    pages = []
    stamp = datetime.now().strftime("%H%M%S%f")
    for i, f in enumerate(files):
        rel = rel_dir / f"{stamp}-{i}.jpg"
        (config.UPLOAD_DIR / rel).write_bytes(await f.read())
        pages.append({"file": str(rel)})

    exist = db.query_one(
        "SELECT * FROM sessions WHERE batch_id=? AND student_id=?", (batch_id, student_id)
    )
    if exist:
        merged = json.loads(exist["pages_json"] or "[]") + pages
        db.execute(
            "UPDATE sessions SET pages_json=? WHERE id=?",
            (json.dumps(merged, ensure_ascii=False), exist["id"]),
        )
        session_id = exist["id"]
    else:
        session_id = db.execute(
            "INSERT INTO sessions(batch_id, student_id, pages_json) VALUES (?,?,?)",
            (batch_id, student_id, json.dumps(pages, ensure_ascii=False)),
        )

    # 更新批次总页数（进度条用）
    total_pages = sum(
        len(json.loads(s["pages_json"] or "[]"))
        for s in db.query_all("SELECT pages_json FROM sessions WHERE batch_id=?", (batch_id,))
    )
    db.execute(
        "UPDATE batches SET progress_json=? WHERE id=?",
        (json.dumps({"total_pages": total_pages, "done_pages": 0}), batch_id),
    )
    return {"code": 0, "data": {"session_id": session_id, "page_count": len(pages)}}
