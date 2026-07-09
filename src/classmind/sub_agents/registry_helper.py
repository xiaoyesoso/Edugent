"""sub_agents 批量注册到 SkillRegistry 的 helper（spec §3.6 + §3.7）。

业务方一行 `register_default_sub_agents(reg, model)` 就能把 3 个内置 Sub Agent +
CodingAgent 全部注册进 skill 样板间，并写好 input/output schema、QPS 等约束。
"""
from __future__ import annotations

from typing import Any

from classmind.data_assets.assets import AssetStore
from classmind.runtime.llm import ChatModel
from classmind.skills.registry import SkillRegistry
from classmind.sub_agents.asset_lookup import AssetLookupSubAgent
from classmind.sub_agents.coding_agent import CodingAgent
from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
from classmind.sub_agents.question_parser import QuestionParserSubAgent
from classmind.sub_agents.tutor import TutorSubAgent


_DEFAULT_QPS = {
    "question_parser": 50,
    "knowledge_graph": 50,
    "tutor": 20,
    "coding_agent": 5,
    "asset_lookup": 30,
}


def _async_runner(agent: Any):
    """Sub Agent 的 run 是 async；包装成 registry 用的 invoker。"""

    async def _run(ctx: Any, payload: Any | None = None) -> Any:
        r = await agent.run(ctx)
        # ModuleResult.data
        if hasattr(r, "data"):
            return r.data
        return r

    return _run


def register_default_sub_agents(
    registry: SkillRegistry,
    model: ChatModel,
    *,
    qps_overrides: dict[str, int] | None = None,
) -> SkillRegistry:
    """把 4 个默认 Sub Agent 全部注册进 `registry`。返回 registry 便于链式。"""
    qps = dict(_DEFAULT_QPS)
    if qps_overrides:
        qps.update(qps_overrides)

    # Sub Agent 实际产出是 dict（具体 key 由各 Sub Agent 自行保证），
    # 为避免 schema 校验脆弱，这里只声明「不需要顶层 schema 强校验」。
    registry.register(
        name="question_parser",
        module=QuestionParserSubAgent(model=model),
        input_schema={},
        output_schema={},
        invoker=_async_runner(QuestionParserSubAgent(model=model)),
        constraints={"qps": qps["question_parser"]},
        monitoring={"emit_step": True, "sink": "default"},
    )
    registry.register(
        name="knowledge_graph",
        module=KnowledgeGraphSubAgent(model=model),
        input_schema={},
        output_schema={},
        invoker=_async_runner(KnowledgeGraphSubAgent(model=model)),
        constraints={"qps": qps["knowledge_graph"]},
        monitoring={"emit_step": True, "sink": "default"},
    )
    registry.register(
        name="tutor",
        module=TutorSubAgent(model=model),
        input_schema={},
        output_schema={},
        invoker=_async_runner(TutorSubAgent(model=model)),
        constraints={"qps": qps["tutor"]},
        monitoring={"emit_step": True, "sink": "default"},
    )
    registry.register(
        name="coding_agent",
        module=CodingAgent(),
        input_schema={},
        output_schema={},
        invoker=_async_runner(CodingAgent()),
        constraints={"qps": qps["coding_agent"]},
        monitoring={"emit_step": True, "sink": "default"},
    )
    return registry


def register_asset_lookup(
    registry: SkillRegistry,
    asset_store: AssetStore,
    *,
    qps: int = 30,
) -> SkillRegistry:
    """把资产检索 Sub Agent 注册进 registry（业务方按需调用）。"""
    agent = AssetLookupSubAgent(store=asset_store)
    registry.register(
        name="asset_lookup",
        module=agent,
        input_schema={},
        output_schema={},
        invoker=_async_runner(AssetLookupSubAgent(store=asset_store)),
        constraints={"qps": qps},
        monitoring={"emit_step": True, "sink": "default"},
    )
    return registry
