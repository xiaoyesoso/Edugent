"""Sub Agent：推题 / 讲题 - 任务 1.4 第三个 Sub Agent。

输入：parsed_question + kg。
输出：pushed_questions（推题列表）+ explanation（讲解带引用 / 置信度，对应 spec agent-runtime 客观性保障）。
"""
from __future__ import annotations

from typing import Any

from classmind.core_loop.modules import Context, Module, ModuleResult
from classmind.runtime.messages import extract_text, normalize_messages
from classmind.runtime.objectivity import get_objectivity_checker
from classmind.runtime.safety import get_safety_filter
from classmind.skills.prompt_loader import load_prompt
from classmind.sub_agents.question_parser import _safe_json_loads


class TutorSubAgent:
    name = "tutor"

    def __init__(self, model: Any) -> None:
        self.model = model

    async def run(self, ctx: Context) -> ModuleResult:
        parsed = ctx.shared_state.get("parsed_question") or {}
        kg = ctx.shared_state.get("kg") or {}

        # 推题
        push_prompt = load_prompt("tutor_push_question", parsed=parsed, kg=kg)
        push_msgs = normalize_messages([{"role": "user", "content": push_prompt}])
        push_resp = await self.model(push_msgs)
        push_text = extract_text(push_resp)
        push_data = _safe_json_loads(push_text) or {"pushed_questions": []}

        # 讲题
        exp_prompt = load_prompt(
            "tutor_explanation",
            question=ctx.user_input,
            parsed=parsed,
            kg=kg,
        )
        exp_msgs = normalize_messages([{"role": "user", "content": exp_prompt}])
        exp_resp = await self.model(exp_msgs)
        exp_text = extract_text(exp_resp)
        exp_data = _safe_json_loads(exp_text) or {
            "explanation": exp_text,
            "source": "未提供",
            "confidence": 0.0,
        }

        # 客观性保障：检测并替换讲解中的偏见内容
        if "explanation" in exp_data:
            exp_data["explanation"] = get_objectivity_checker().check_and_replace(
                exp_data["explanation"]
            )

        # 内容安全风控：敏感关键词拦截 + PII 脱敏
        safety = get_safety_filter().check_and_sanitize(exp_data.get("explanation", ""))
        if not safety.passed:
            ctx.shared_state["tutor_output"] = {
                "pushed": [],
                "explanation": {
                    "explanation": safety.sanitized_text,
                    "source": "安全风控拦截",
                    "confidence": 0.0,
                    "safety_blocked": True,
                    "safety_category": safety.category,
                    "safety_detail": safety.detail,
                },
            }
            return ModuleResult(
                success=True,
                data={"tutor_output": ctx.shared_state["tutor_output"]},
            )
        exp_data["explanation"] = safety.sanitized_text

        # 对推题 stem 同样做 PII 脱敏
        pushed = push_data.get("pushed_questions", [])
        for q in pushed:
            if isinstance(q, dict) and "stem" in q:
                q["stem"] = get_safety_filter().sanitize_pii(q["stem"])

        ctx.shared_state["tutor_output"] = {
            "pushed": pushed,
            "explanation": exp_data,
        }
        return ModuleResult(
            success=True,
            data={"tutor_output": ctx.shared_state["tutor_output"]},
        )
