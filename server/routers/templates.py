# 模板：文本答案 / 批改要求 / 参考图
import json
from pathlib import Path

from fastapi import APIRouter, Body, File, UploadFile

import config
import db

router = APIRouter(prefix="/api/templates", tags=["templates"])


def _to_dict(t):
    d = dict(t)
    d["answers"] = json.loads(d.pop("answers_json") or "[]")
    return d


@router.get("")
def list_templates():
    rows = [_to_dict(t) for t in db.query_all("SELECT * FROM templates ORDER BY id DESC")]
    return {"code": 0, "data": rows}


@router.post("")
def save_template(tpl: dict = Body(...)):
    title = (tpl.get("title") or "").strip()
    question_type = tpl.get("question_type") or "客观"
    requirements = (tpl.get("requirements") or "").strip()
    if not title:
        return {"code": 1, "message": "模板缺少标题"}
    # 作文批改必须提供题目/写作要求（作文没有标准答案，要求就是判题依据）
    if question_type == "作文" and not requirements:
        return {"code": 1, "message": "作文批改请填写作文题目/写作要求"}
    answers = tpl.get("answers") or []
    answers_json = json.dumps(
        [{"no": a["no"], "text": (a.get("text") or "").strip()} for a in answers],
        ensure_ascii=False,
    )
    if tpl.get("id"):
        db.execute(
            "UPDATE templates SET title=?, question_type=?, requirements=?, answers_json=?, grading_rules=?, "
            "version=version+1, updated_at=datetime('now','localtime') WHERE id=?",
            (title, question_type, requirements, answers_json,
             (tpl.get("grading_rules") or "").strip(), tpl["id"]),
        )
        return {"code": 0, "data": {"id": tpl["id"]}}
    tpl_id = db.execute(
        "INSERT INTO templates(title, question_type, requirements, answers_json, grading_rules) VALUES (?,?,?,?,?)",
        (title, question_type, requirements, answers_json,
         (tpl.get("grading_rules") or "").strip()),
    )
    return {"code": 0, "data": {"id": tpl_id}}


@router.delete("/{tpl_id}")
def delete_template(tpl_id: int):
    """删除模板（同时清理参考图文件）"""
    tpl = db.query_one("SELECT * FROM templates WHERE id=?", (tpl_id,))
    if not tpl:
        return {"code": 1, "message": "模板不存在"}
    db.execute("DELETE FROM templates WHERE id=?", (tpl_id,))
    if tpl.get("reference_image"):
        try:
            (config.UPLOAD_DIR / tpl["reference_image"]).unlink(missing_ok=True)
        except OSError:
            pass
    return {"code": 0, "data": None}


@router.post("/{tpl_id}/reference")
async def upload_reference(tpl_id: int, file: UploadFile = File(...)):
    """上传答案/空白作业参考图（用于题目定位与答案比对，P2 配准）"""
    tpl = db.query_one("SELECT * FROM templates WHERE id=?", (tpl_id,))
    if not tpl:
        return {"code": 1, "message": "模板不存在"}
    rel_dir = Path("templates") / str(tpl_id)
    abs_dir = config.UPLOAD_DIR / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)
    rel_path = rel_dir / "reference.jpg"
    (config.UPLOAD_DIR / rel_path).write_bytes(await file.read())
    db.execute("UPDATE templates SET reference_image=? WHERE id=?", (str(rel_path), tpl_id))
    return {"code": 0, "data": {"reference_image": str(rel_path)}}
