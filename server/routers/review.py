# 复核台 / 追加要求 / 统计
import json

from fastapi import APIRouter, Body

import db

router = APIRouter(prefix="/api", tags=["review"])


@router.get("/batches/{batch_id}/results")
def list_results(batch_id: int, status: str = "all"):
    sql = "SELECT * FROM results WHERE batch_id=?"
    params = [batch_id]
    if status == "pending":
        sql += " AND verdict='pending'"
    sql += " ORDER BY (verdict='pending') DESC, id ASC LIMIT 300"
    rows = db.query_all(sql, params)
    for r in rows:
        r["questionBox"] = json.loads(r.pop("question_box_json")) if r.get("question_box_json") else None
        r["wrongChars"] = json.loads(r.pop("wrong_chars_json")) if r.get("wrong_chars_json") else []
    return {"code": 0, "data": rows}


@router.patch("/results/{result_id}")
def update_result(result_id: int, verdict: str = Body(...), comment: str = Body("")):
    db.execute(
        "UPDATE results SET verdict=?, comment=?, review_status='teacher' WHERE id=?",
        (verdict, comment, result_id),
    )
    return {"code": 0, "data": None}


@router.post("/batches/{batch_id}/rules")
def add_rule(batch_id: int, rule: str = Body(..., embed=True)):
    """中途追加批改要求：落库 append-only，并触发重批（受影响题目全部重判）"""
    from . import grading

    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not batch:
        return {"code": 1, "message": "批次不存在"}
    rule = (rule or "").strip()
    if not rule:
        return {"code": 1, "message": "规则不能为空"}
    rules = json.loads(batch["extra_rules_json"] or "[]") + [rule]
    db.execute(
        "UPDATE batches SET extra_rules_json=? WHERE id=?",
        (json.dumps(list(dict.fromkeys(rules)), ensure_ascii=False), batch_id),
    )
    grading.grade_batch(batch_id, extra_rules=[rule])
    return {"code": 0, "data": {"started": True}}


@router.get("/batches/{batch_id}/stats")
def get_stats(batch_id: int):
    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not batch:
        return {"code": 1, "message": "批次不存在"}
    return {
        "code": 0,
        "data": {
            "status": batch["status"],
            "stats": json.loads(batch["stats_json"]) if batch["stats_json"] else None,
            "extra_rules": json.loads(batch["extra_rules_json"] or "[]"),
        },
    }
