"""Sub Agent：知识图谱检索 - 任务 1.4 第二个 Sub Agent。

输入：parsed_question 中的知识点。
输出：related_concepts / prerequisites。
阶段一使用规则化知识图谱（mock data）；阶段二接入真实 KG（spec 任务 2.10、4.5）。
"""
from __future__ import annotations

from typing import Any

from classmind.core_loop.modules import Context, Module, ModuleResult
from classmind.runtime.messages import extract_text, normalize_messages
from classmind.sub_agents.question_parser import _safe_json_loads


# 阶段一 mock 知识图谱 - 七年级数学人教版
MOCK_KG: dict[str, dict[str, Any]] = {
    "一元一次方程": {
        "related_concepts": ["方程的解", "等式性质", "移项规则"],
        "prerequisites": ["整式运算", "代数式"],
    },
    "二元一次方程组": {
        "related_concepts": ["代入消元", "加减消元", "方程的解"],
        "prerequisites": ["一元一次方程", "整式运算"],
    },
    "三角形": {
        "related_concepts": ["内角和", "外角", "全等三角形"],
        "prerequisites": ["角", "线段"],
    },
}


class KnowledgeGraphSubAgent:
    name = "knowledge_graph"

    PROMPT = (
        "你是一个知识图谱检索助手。基于以下知识点列表，"
        "返回 JSON（只返回 JSON）：\n"
        "{ related_concepts: string[], prerequisites: string[] }\n"
        "知识点：{kps}"
    )

    def __init__(self, model: Any) -> None:
        self.model = model

    async def run(self, ctx: Context) -> ModuleResult:
        parsed: dict[str, Any] = ctx.shared_state.get("parsed_question") or {}
        kps: list[str] = parsed.get("knowledge_points", [])
        if not kps:
            return ModuleResult(success=False, error="no_knowledge_points")

        # 1) 规则化查 mock KG
        related: list[str] = []
        prereq: list[str] = []
        for kp in kps:
            entry = MOCK_KG.get(kp)
            if entry is None:
                continue
            for c in entry["related_concepts"]:
                if c not in related:
                    related.append(c)
            for p in entry["prerequisites"]:
                if p not in prereq:
                    prereq.append(p)

        # 2) 用 LLM 增强补充（如果 LLM 可用）
        try:
            prompt = self.PROMPT.format(kps=kps)
            msgs = normalize_messages([{"role": "user", "content": prompt}])
            resp = await self.model(msgs)
            text = extract_text(resp)
            llm_data = _safe_json_loads(text) or {}
            for c in llm_data.get("related_concepts", []):
                if c not in related:
                    related.append(c)
            for p in llm_data.get("prerequisites", []):
                if p not in prereq:
                    prereq.append(p)
        except Exception:
            # 阶段一 LLM 不可用时退回 mock 数据
            pass

        ctx.shared_state["kg"] = {
            "related_concepts": related,
            "prerequisites": prereq,
        }
        return ModuleResult(success=True, data={"kg": ctx.shared_state["kg"]})
