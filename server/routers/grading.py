# 批改触发与进度：异步线程池并发，前端轮询进度
import json
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Body

import config
import db
from services import grader, stats

router = APIRouter(prefix="/api", tags=["grading"])


def run_batch(batch_id: int, extra_rules=()):
    """批次批改（后台线程）：逐页并发判题 → 写 results → 汇总统计"""
    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    template = db.query_one("SELECT * FROM templates WHERE id=?", (batch["template_id"],))
    rules = json.loads(batch["extra_rules_json"] or "[]") + [r for r in extra_rules if r]
    rules = list(dict.fromkeys(rules))  # 去重保序

    # 重批场景：清理旧结果
    db.execute("DELETE FROM results WHERE batch_id=?", (batch_id,))

    sessions = db.query_all("SELECT * FROM sessions WHERE batch_id=?", (batch_id,))
    jobs = []
    for s in sessions:
        for page_index, page in enumerate(json.loads(s["pages_json"] or "[]")):
            jobs.append((s["id"], page_index, page))

    total = len(jobs)
    db.execute(
        "UPDATE batches SET status='grading', progress_json=? WHERE id=?",
        (json.dumps({"total_pages": total, "done_pages": 0}), batch_id),
    )

    done_counter = {"n": 0}
    lock = threading.Lock()

    def handle(job):
        session_id, page_index, page = job
        try:
            results = grader.grade_page(config.UPLOAD_DIR / page["file"], template, rules)
            for r in results:
                db.execute(
                    "INSERT INTO results(session_id, batch_id, page_index, question_no, verdict, "
                    "confidence, question_box_json, student_answer, standard_answer, "
                    "wrong_chars_json, comment) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        session_id, batch_id, page_index, r["question_no"], r["verdict"],
                        r["confidence"], r["question_box_json"], r["student_answer"],
                        r["standard_answer"], r["wrong_chars_json"], r["comment"],
                    ),
                )
        except Exception as e:
            print(f"[grade] 页面判题失败 session={session_id} page={page_index}: {e}")
        finally:
            with lock:
                done_counter["n"] += 1
                db.execute(
                    "UPDATE batches SET progress_json=? WHERE id=?",
                    (json.dumps({"total_pages": total, "done_pages": done_counter["n"]}), batch_id),
                )

    with ThreadPoolExecutor(max_workers=config.VLM_CONCURRENCY) as ex:
        list(ex.map(handle, jobs))

    db.execute(
        "UPDATE batches SET status='reviewing', stats_json=? WHERE id=?",
        (json.dumps(stats.compute_stats(batch_id)), batch_id),
    )


@router.post("/batches/{batch_id}/grade")
def grade_batch(batch_id: int, extra_rules: list[str] = Body(default=[])):
    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not batch:
        return {"code": 1, "message": "批次不存在"}
    # 追加规则落库（append-only）
    if extra_rules:
        rules = json.loads(batch["extra_rules_json"] or "[]") + [r for r in extra_rules if r]
        db.execute(
            "UPDATE batches SET extra_rules_json=? WHERE id=?",
            (json.dumps(list(dict.fromkeys(rules)), ensure_ascii=False), batch_id),
        )
    threading.Thread(target=run_batch, args=(batch_id, extra_rules), daemon=True).start()
    return {"code": 0, "data": {"started": True}}


@router.get("/batches/{batch_id}/progress")
def batch_progress(batch_id: int):
    batch = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
    if not batch:
        return {"code": 1, "message": "批次不存在"}
    return {
        "code": 0,
        "data": {
            "status": batch["status"],
            "progress": json.loads(batch["progress_json"] or "{}"),
            "stats": json.loads(batch["stats_json"]) if batch["stats_json"] else None,
        },
    }
