"""学生画像 / 班级画像查询 Tool。"""
from __future__ import annotations

import json
from typing import Any

from classmind.db.connection import get_db
from classmind.tools.base import ReadOnlyToolBase, json_chunk


class StudentProfileTool(ReadOnlyToolBase):
    """查询学生画像，包括薄弱点、最近错题、知识点掌握度。"""

    name: str = "student_profile_query"
    description: str = (
        "Query a student's learning profile including weak points, "
        "recent wrong questions and mastery levels."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "string",
                "description": "Student user id, e.g. 'student_001'.",
            },
        },
        "required": ["user_id"],
    }

    async def call(self, user_id: str) -> Any:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM student_profiles WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                return json_chunk({"found": False, "profile": None})
            return json_chunk({
                "found": True,
                "profile": {
                    "user_id": row["user_id"],
                    "grade": row["grade"],
                    "weak_points": json.loads(row["weak_points"] or "[]"),
                    "recent_wrongs": json.loads(row["recent_wrongs"] or "[]"),
                    "mastery": json.loads(row["mastery"] or "{}"),
                },
            })
        finally:
            conn.close()


class ClassProfileTool(ReadOnlyToolBase):
    """查询班级画像，包括平均分、薄弱点和共性错误。"""

    name: str = "class_profile_query"
    description: str = (
        "Query a class learning profile including average score, "
        "weak points and common mistakes."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "class_id": {
                "type": "string",
                "description": "Class id, e.g. 'class_001'.",
            },
        },
        "required": ["class_id"],
    }

    async def call(self, class_id: str) -> Any:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM class_profiles WHERE class_id = ?",
                (class_id,),
            ).fetchone()
            if row is None:
                return json_chunk({"found": False, "profile": None})
            return json_chunk({
                "found": True,
                "profile": {
                    "class_id": row["class_id"],
                    "grade": row["grade"],
                    "subject": row["subject"],
                    "avg_score": row["avg_score"],
                    "weak_points": json.loads(row["weak_points"] or "[]"),
                    "common_mistakes": json.loads(row["common_mistakes"] or "[]"),
                },
            })
        finally:
            conn.close()
