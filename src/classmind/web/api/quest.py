"""任务卡 API：按知识点返回学习目标、任务步骤与 Agent 提示。"""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException

from classmind.db.connection import get_db

router = APIRouter()


def _parse_json(text: str | None) -> Any:
    if not text:
        return []
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return []


@router.get("/quest/{knowledge_point}")
async def get_quest(knowledge_point: str) -> dict[str, Any]:
    """返回指定知识点的任务卡元数据。"""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM quest_templates WHERE knowledge_point = ?",
            (knowledge_point,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="quest template not found")
        return {
            "knowledge_point": row["knowledge_point"],
            "subject": row["subject"],
            "grade": row["grade"],
            "goals": _parse_json(row["goals"]),
            "tasks": _parse_json(row["tasks"]),
            "rewards": _parse_json(row["rewards"]),
            "agent_hint": row["agent_hint"],
        }
    finally:
        conn.close()
