# SQLite 单文件数据库：初始化 + 查询助手
import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS classes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS students (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  class_id INTEGER NOT NULL,
  no INTEGER DEFAULT 0,
  name TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS templates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  subject TEXT DEFAULT '语文',
  question_type TEXT DEFAULT '客观',
  version INTEGER DEFAULT 1,
  requirements TEXT DEFAULT '',
  answers_json TEXT DEFAULT '[]',
  grading_rules TEXT DEFAULT '',
  reference_image TEXT,
  reference_boxes_json TEXT,
  created_at TEXT DEFAULT (datetime('now','localtime')),
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS batches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  template_id INTEGER NOT NULL,
  template_version INTEGER DEFAULT 1,
  class_id INTEGER,
  title TEXT,
  status TEXT DEFAULT 'created',
  extra_rules_json TEXT DEFAULT '[]',
  stats_json TEXT,
  progress_json TEXT DEFAULT '{"total_pages":0,"done_pages":0}',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_id INTEGER NOT NULL,
  student_id INTEGER,
  pages_json TEXT DEFAULT '[]',
  status TEXT DEFAULT 'created',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL,
  batch_id INTEGER NOT NULL,
  page_index INTEGER DEFAULT 0,
  question_no INTEGER,
  verdict TEXT DEFAULT 'pending',
  confidence REAL DEFAULT 0,
  question_box_json TEXT,
  student_answer TEXT DEFAULT '',
  standard_answer TEXT DEFAULT '',
  wrong_chars_json TEXT,
  comment TEXT DEFAULT '',
  review_status TEXT DEFAULT 'ai',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS grade_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  template_id INTEGER,
  image TEXT,
  questions_json TEXT DEFAULT '[]',
  extra_rules_json TEXT DEFAULT '[]',
  status TEXT DEFAULT 'done',
  error TEXT DEFAULT '',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
"""


def get_conn():
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        # 兼容旧库：补列
        cols = [r[1] for r in conn.execute("PRAGMA table_info(templates)")]
        if "requirements" not in cols:
            conn.execute("ALTER TABLE templates ADD COLUMN requirements TEXT DEFAULT ''")
        gcols = [r[1] for r in conn.execute("PRAGMA table_info(grade_records)")]
        if "status" not in gcols:
            conn.execute("ALTER TABLE grade_records ADD COLUMN status TEXT DEFAULT 'done'")
        if "error" not in gcols:
            conn.execute("ALTER TABLE grade_records ADD COLUMN error TEXT DEFAULT ''")
        conn.commit()
    finally:
        conn.close()


def query_all(sql, params=()):
    conn = get_conn()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_one(sql, params=()):
    conn = get_conn()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()
