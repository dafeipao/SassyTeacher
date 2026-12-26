# 班级 / 花名册
from fastapi import APIRouter, Body

import db

router = APIRouter(prefix="/api/classes", tags=["classes"])


@router.get("")
def list_classes():
    return {"code": 0, "data": db.query_all("SELECT * FROM classes ORDER BY id DESC")}


@router.post("")
def create_class(name: str = Body(..., embed=True)):
    if not name or not name.strip():
        return {"code": 1, "message": "班级名不能为空"}
    class_id = db.execute("INSERT INTO classes(name) VALUES (?)", (name.strip(),))
    return {"code": 0, "data": {"id": class_id}}


@router.get("/{class_id}/students")
def list_students(class_id: int):
    rows = db.query_all("SELECT * FROM students WHERE class_id=? ORDER BY no ASC", (class_id,))
    return {"code": 0, "data": rows}


@router.post("/{class_id}/students")
def add_student(class_id: int, no: int = Body(...), name: str = Body(...)):
    if not name or not name.strip():
        return {"code": 1, "message": "姓名不能为空"}
    db.execute("INSERT INTO students(class_id, no, name) VALUES (?,?,?)", (class_id, no, name.strip()))
    return {"code": 0, "data": None}
