"""知识点查询 Tool。"""
from __future__ import annotations

import json
from typing import Any

from classmind.db.connection import get_db
from classmind.tools.base import ReadOnlyToolBase, json_chunk


class KnowledgeQueryTool(ReadOnlyToolBase):
    """按名称或关键词查询知识点定义、前置知识与相关概念。"""

    name: str = "knowledge_query"
    description: str = (
        "Query knowledge point definitions, prerequisites and related concepts "
        "by name or keyword. Returns a list of matching knowledge points."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "keyword": {
                "type": "string",
                "description": "Knowledge point name or keyword, e.g. '一元二次方程'.",
            },
            "subject": {
                "type": "string",
                "description": "Optional subject filter, e.g. '数学'.",
            },
        },
        "required": ["keyword"],
    }

    async def call(self, keyword: str, subject: str = "") -> Any:
        conn = get_db()
        try:
            like = f"%{keyword}%"
            if subject:
                rows = conn.execute(
                    """
                    SELECT name, definition, prerequisites, related, difficulty
                    FROM knowledge_points
                    WHERE name LIKE ? AND subject = ?
                    LIMIT 5
                    """,
                    (like, subject),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT name, definition, prerequisites, related, difficulty
                    FROM knowledge_points
                    WHERE name LIKE ?
                    LIMIT 5
                    """,
                    (like,),
                ).fetchall()
            results = []
            for r in rows:
                results.append({
                    "name": r["name"],
                    "definition": r["definition"],
                    "prerequisites": json.loads(r["prerequisites"] or "[]"),
                    "related": json.loads(r["related"] or "[]"),
                    "difficulty": r["difficulty"],
                })
            return json_chunk({"results": results})
        finally:
            conn.close()
