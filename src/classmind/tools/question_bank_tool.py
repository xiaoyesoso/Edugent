"""题库查询 Tool。"""
from __future__ import annotations

import json
from typing import Any

from classmind.db.connection import get_db
from classmind.tools.base import ReadOnlyToolBase, json_chunk


class QuestionBankTool(ReadOnlyToolBase):
    """按知识点和难度查询题库中的题目。"""

    name: str = "question_bank_search"
    description: str = (
        "Search the question bank by knowledge point and optional difficulty. "
        "Returns a list of questions with stem, answer and analysis."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "knowledge_point": {
                "type": "string",
                "description": "Knowledge point name, e.g. '一元二次方程'.",
            },
            "difficulty": {
                "type": "string",
                "description": "Optional difficulty filter: 基础 / 中等 / 提高.",
            },
            "limit": {
                "type": "integer",
                "description": "Max number of questions to return (default 3).",
                "default": 3,
            },
        },
        "required": ["knowledge_point"],
    }

    async def call(
        self,
        knowledge_point: str,
        difficulty: str = "",
        limit: int = 3,
    ) -> Any:
        conn = get_db()
        try:
            like = f"%{knowledge_point}%"
            if difficulty:
                rows = conn.execute(
                    """
                    SELECT stem, answer, analysis, knowledge_points, difficulty, question_type
                    FROM questions
                    WHERE knowledge_points LIKE ? AND difficulty = ?
                    LIMIT ?
                    """,
                    (like, difficulty, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT stem, answer, analysis, knowledge_points, difficulty, question_type
                    FROM questions
                    WHERE knowledge_points LIKE ?
                    LIMIT ?
                    """,
                    (like, limit),
                ).fetchall()
            results = []
            for r in rows:
                results.append({
                    "stem": r["stem"],
                    "answer": r["answer"],
                    "analysis": r["analysis"],
                    "knowledge_points": json.loads(r["knowledge_points"] or "[]"),
                    "difficulty": r["difficulty"],
                    "type": r["question_type"],
                })
            return json_chunk({"results": results})
        finally:
            conn.close()
