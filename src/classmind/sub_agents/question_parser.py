"""Sub Agent：题目解析 - 任务 1.4 第一个 Sub Agent。

输入：学生提交的原始题目文本。
输出：知识点 / 题型 / 难度 / 解题步骤结构。
"""
from __future__ import annotations

import json
from typing import Any

from classmind.core_loop.modules import Context, Module, ModuleResult
from classmind.runtime.messages import extract_text, normalize_messages


class QuestionParserSubAgent:
    name = "question_parser"

    PROMPT = (
        "你是一个数学题目解析助手。请从下列题目中提取结构化信息，"
        "返回 JSON（只返回 JSON，不要其他文字），"
        "包含 knowledge_points / question_type / difficulty / answer_struct.steps：\n"
        "题目：{question}"
    )

    def __init__(self, model: Any) -> None:
        self.model = model

    async def run(self, ctx: Context) -> ModuleResult:
        prompt = self.PROMPT.format(question=ctx.user_input)
        msgs = normalize_messages([{"role": "user", "content": prompt}])
        try:
            resp = await self.model(msgs)
        except Exception as e:  # noqa: BLE001
            return ModuleResult(success=False, error=f"llm_call_failed: {e!r}")

        text = extract_text(resp)
        parsed = _safe_json_loads(text)
        if parsed is None:
            return ModuleResult(
                success=False,
                error=f"json_parse_failed: {text[:200]}",
            )

        ctx.shared_state["parsed_question"] = parsed
        return ModuleResult(success=True, data={"parsed": parsed})


def _safe_json_loads(text: str) -> dict[str, Any] | None:
    text = text.strip()
    # 截取首个 {...}
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
