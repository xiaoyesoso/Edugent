"""SQLite 数据连接与初始化。"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any


DEFAULT_DB_PATH = Path(os.environ.get("CLASSMIND_DB_PATH", "/app/data/classmind.db"))


_INIT_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    grade TEXT,
    name TEXT NOT NULL UNIQUE,
    definition TEXT,
    prerequisites TEXT,  -- JSON list
    related TEXT,        -- JSON list
    difficulty TEXT      -- 基础 / 中等 / 提高
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    grade TEXT,
    stem TEXT NOT NULL,
    answer TEXT,
    analysis TEXT,
    knowledge_points TEXT, -- JSON list
    difficulty TEXT,
    question_type TEXT
);

CREATE TABLE IF NOT EXISTS student_profiles (
    user_id TEXT PRIMARY KEY,
    grade TEXT,
    weak_points TEXT,      -- JSON list
    recent_wrongs TEXT,    -- JSON list
    mastery TEXT           -- JSON dict
);

CREATE TABLE IF NOT EXISTS class_profiles (
    class_id TEXT PRIMARY KEY,
    grade TEXT,
    subject TEXT,
    avg_score REAL,
    weak_points TEXT,      -- JSON list
    common_mistakes TEXT   -- JSON list
);

CREATE TABLE IF NOT EXISTS lesson_keypoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    grade TEXT,
    unit TEXT,
    lesson TEXT,
    key_point TEXT,
    difficulty TEXT,
    suggested_hours REAL
);

CREATE TABLE IF NOT EXISTS memories (
    user_id TEXT NOT NULL,
    session_id TEXT,
    role TEXT,
    content TEXT NOT NULL,
    ts REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memories_user ON memories(user_id, ts);

CREATE TABLE IF NOT EXISTS quest_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    knowledge_point TEXT NOT NULL UNIQUE,
    subject TEXT NOT NULL,
    grade TEXT,
    goals TEXT,            -- JSON list
    tasks TEXT,            -- JSON list of {id, title, description, action}
    rewards TEXT,          -- JSON list
    agent_hint TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('student', 'teacher')),
    created_at REAL NOT NULL
);
"""


def ensure_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def init_db(db_path: Path | None = None) -> None:
    """初始化 SQLite 库表。"""
    path = db_path or DEFAULT_DB_PATH
    ensure_dir(path)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(_INIT_SQL)
        conn.commit()
    finally:
        conn.close()


def get_db(db_path: Path | None = None) -> sqlite3.Connection:
    """返回一个 SQLite 连接（自动创建库表）。"""
    path = db_path or DEFAULT_DB_PATH
    ensure_dir(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn
