# 统计服务：批次结果聚合
import json

import db


def compute_stats(batch_id):
    rows = db.query_all("SELECT verdict FROM results WHERE batch_id=?", (batch_id,))
    total = len(rows)
    count = {v: sum(1 for r in rows if r["verdict"] == v) for v in
             ("correct", "wrong", "half", "pending", "subjective")}
    return {"total": total, **count}


def top_wrong_chars(batch_id, limit=20):
    """TODO(P2) 高频错别字榜：聚合 results.wrong_chars_json 中 written->correct 计数"""
    raise NotImplementedError("P2 实现：高频错别字统计")


def class_report(batch_id):
    """TODO(P2) 按学生学情表：sessions × results 透视"""
    raise NotImplementedError("P2 实现：按学生学情表")
