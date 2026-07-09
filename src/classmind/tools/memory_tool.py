"""记忆读写 Tool（短期/中期记忆统一入口）。"""
from __future__ import annotations

import time
from typing import Any

from classmind.db.connection import get_db
from classmind.tools.base import ReadOnlyToolBase, json_chunk, ToolBase


class MemoryReadTool(ReadOnlyToolBase):
    """读取某用户最近 N 条记忆记录。"""

    name: str = "memory_read"
    description: str = (
        "Read recent memory records for a user. "
        "Returns the latest N conversation snippets."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "string",
                "description": "User id, e.g. 'student_001'.",
            },
            "limit": {
                "type": "integer",
                "description": "Number of recent records to return (default 5).",
                "default": 5,
            },
        },
        "required": ["user_id"],
    }

    async def call(self, user_id: str, limit: int = 5) -> Any:
        conn = get_db()
        try:
            rows = conn.execute(
                """
                SELECT role, content, ts FROM memories
                WHERE user_id = ?
                ORDER BY ts DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            records = [
                {"role": r["role"], "content": r["content"], "ts": r["ts"]}
                for r in rows
            ]
            return json_chunk({"records": records})
        finally:
            conn.close()


class MemoryWriteTool(ToolBase):
    """写入一条记忆记录。"""

    name: str = "memory_write"
    description: str = (
        "Write a memory record for a user. "
        "Used to persist conversation context across sessions."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "string",
                "description": "User id, e.g. 'student_001'.",
            },
            "role": {
                "type": "string",
                "description": "Role of the message: 'user' or 'agent'.",
            },
            "content": {
                "type": "string",
                "description": "Content to remember.",
            },
        },
        "required": ["user_id", "role", "content"],
    }
    is_read_only: bool = False
    is_concurrency_safe: bool = True

    async def check_permissions(self, tool_input: dict[str, Any], context: Any) -> Any:
        from agentscope.permission import (
            PermissionDecision,
            PermissionBehavior,
        )
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Memory write allowed.",
        )

    async def call(self, user_id: str, role: str, content: str) -> Any:
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO memories (user_id, role, content, ts) VALUES (?, ?, ?, ?)",
                (user_id, role, content, time.time()),
            )
            conn.commit()
            return json_chunk({"success": True})
        finally:
            conn.close()
