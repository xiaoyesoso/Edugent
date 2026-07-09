"""自学 App 端到端 demo - 任务 1.4 验收点。

按 spec Scenario「在自学 App 中编排一次解题流程」：
学生提交一道数学题 → Orchestrator 顺序执行
  题目解析 → 知识图谱检索 → 推题/讲题 → 记忆 → 评估
"""
from __future__ import annotations

from typing import Any

from agentscope.model import ChatModelBase

from classmind.core_loop.modules import (
    EvaluationModule,
    MemoryModule,
)
from classmind.core_loop.orchestrator import Orchestrator
from classmind.core_loop.pipeline import make_self_study_pipeline
from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
from classmind.sub_agents.question_parser import QuestionParserSubAgent
from classmind.sub_agents.tutor import TutorSubAgent


def build_self_study_orchestrator(model: ChatModelBase) -> Orchestrator:
    """构造自学 App 的 Orchestrator（包含 3 个 Sub Agent + 记忆 + 评估）。"""
    sub_agent_modules = {
        "question_parser": QuestionParserSubAgent(model=model),
        "knowledge_graph": KnowledgeGraphSubAgent(model=model),
        "tutor": TutorSubAgent(model=model),
    }
    pipeline = make_self_study_pipeline(
        sub_agent_modules=sub_agent_modules,
        memory_module=MemoryModule(),
        evaluation_module=EvaluationModule(),
    )
    return Orchestrator(pipeline=pipeline, scenario="self_study")


async def run_self_study(question: str, model: ChatModelBase, user_id: str | None = None) -> dict[str, Any]:
    """运行一次自学 App 端到端流程并返回结构化结果。"""
    orch = build_self_study_orchestrator(model=model)
    result = await orch.run(user_input=question, user_id=user_id)
    # 顺序编排把每个 module 的 data 收集到 outputs，键名 = module.name
    out = result.data
    question = (out.get("question_parser") or {}).get("parsed")
    kg = (out.get("knowledge_graph") or {}).get("kg")
    tutor_out = (out.get("tutor") or {}).get("tutor_output")

    return {
        "success": result.success,
        "error": result.error,
        "trace_id": out.get("trace_id"),
        "parsed_question": question,
        "kg": kg,
        "tutor_output": tutor_out,
        "steps": [
            {
                "module": s.module,
                "success": s.success,
                "latency_ms": round(s.latency_ms, 2),
                "error": s.error,
            }
            for s in (out.get("trace").steps if out.get("trace") else [])
        ],
    }
