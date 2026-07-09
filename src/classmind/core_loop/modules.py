"""Orchestrator 模块抽象 - 任务 1.2。

将 spec 中的「规划、决策、工具调用、记忆读写、结果评估」5 个模块抽象为统一接口，
并以 `Module` 协议 + `Context` 共享上下文的形式让任意业务侧（自学 App、导学案）复用。

设计原则：
- 模块是纯协议（Protocol），不依赖任何具体 LLM / 工具实现 → 可单测、可替换。
- 模块间通过 `Context.shared_state` 传值，避免隐式全局状态。
- 每个模块的执行都会通过 `Trace.add_step` 记录埋点（对接任务 1.5 指标 schema）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from classmind.evaluation.tracer import StepRecord, Trace, TraceRecorder


@dataclass
class Context:
    """一次 Orchestrator.run 的共享上下文。

    业务侧（自学 App）的输入通过 user_input / scenario 注入；
    模块间通过 shared_state 共享中间结果（题目解析 → 知识图谱检索 → 推题/讲题）。
    """
    user_input: str
    scenario: str  # "self_study" | "generic"
    trace: Trace
    shared_state: dict[str, Any] = field(default_factory=dict)
    user_id: str | None = None

    def get(self, key: str, default: Any = None) -> Any:
        return self.shared_state.get(key, default)

    def put(self, key: str, value: Any) -> None:
        self.shared_state[key] = value


@dataclass
class ModuleResult:
    """模块执行结果。"""
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@runtime_checkable
class Module(Protocol):
    """Orchestrator 模块统一接口。

    实现类应明确指定 name（用于 trace / 日志），并实现 async run(ctx) → ModuleResult。
    """
    name: str

    async def run(self, ctx: Context) -> ModuleResult: ...


# ---------------------------------------------------------------------------
# 5 大模块的最小可用实现（任务 1.2 抽象基线）
# ---------------------------------------------------------------------------


class PlanningModule:
    """规划模块：基于 user_input + 已有 state 产出「下一步要调用哪些 Sub Agent」的计划。"""

    name = "planning"

    def __init__(self, default_plan: list[str] | None = None) -> None:
        self.default_plan = default_plan or []

    async def run(self, ctx: Context) -> ModuleResult:
        ctx.shared_state.setdefault("plan", self.default_plan.copy())
        return ModuleResult(success=True, data={"plan": ctx.shared_state["plan"]})


class DecisionModule:
    """决策模块：检查 plan 中下一步是否可执行（输入是否齐备、是否需要回退）。"""

    name = "decision"

    async def run(self, ctx: Context) -> ModuleResult:
        plan: list[str] = ctx.shared_state.get("plan", [])
        next_step = plan[0] if plan else None
        return ModuleResult(success=True, data={"next_step": next_step})


class ToolCallModule:
    """工具调用模块：依据 plan 调用注册的 Sub Agent / Tool，并把结果写回 state。

    阶段一：直接调用 Sub Agent 函数引用；阶段三接入 skill 样板间（spec sub-agents-tools）。
    """

    name = "tool_call"

    def __init__(self, registry: dict[str, Any] | None = None) -> None:
        # registry: name → callable[[Context], Awaitable[ModuleResult]]
        self.registry = registry or {}

    async def run(self, ctx: Context) -> ModuleResult:
        plan: list[str] = ctx.shared_state.get("plan", [])
        if not plan:
            return ModuleResult(success=True, data={"called": []})

        called = []
        for step_name in list(plan):
            fn = self.registry.get(step_name)
            if fn is None:
                return ModuleResult(
                    success=False,
                    error=f"Unknown sub-agent / tool: {step_name}",
                )
            result = await fn(ctx)
            if not result.success:
                return ModuleResult(
                    success=False,
                    error=f"{step_name} failed: {result.error}",
                    data={"called": called, "partial": result.data},
                )
            called.append(step_name)
            ctx.shared_state.setdefault("sub_agent_results", {})[step_name] = result.data

        # 默认消费完 plan
        ctx.shared_state["plan"] = []
        return ModuleResult(success=True, data={"called": called})


class MemoryModule:
    """记忆读写模块：阶段一仅做 stub；阶段三接入短/中/长期三级（spec working-context-memory）。"""

    name = "memory"

    def __init__(
        self,
        writer: Any | None = None,
        reader: Any | None = None,
        *,
        short_term: Any | None = None,
        medium_term: Any | None = None,
        long_term: Any | None = None,
    ) -> None:
        self.writer = writer
        self.reader = reader
        # 阶段三：默认用进程内 store，业务方可注入自定义 store
        from classmind.memory import (
            LongTermMemory,
            MediumTermMemory,
            ShortTermMemory,
        )

        self.short_term = short_term or ShortTermMemory()
        self.medium_term = medium_term or MediumTermMemory()
        self.long_term = long_term or LongTermMemory()

    async def run(self, ctx: Context) -> ModuleResult:
        # 兼容旧钩子：业务方注入的 writer / reader 仍可工作
        if self.writer is not None:
            await self.writer(ctx)
        if self.reader is not None:
            await self.reader(ctx)

        # 阶段三：默认行为 ——
        # 1) 把当前 user_input 写入短期记忆
        if ctx.user_id:
            self.short_term.append(ctx.user_id, ctx.user_input)
            # 2) 长期画像（如果有）写入 ctx.shared_state 供下游使用
            profile = self.long_term.get_profile(ctx.user_id, app=ctx.scenario)
            ctx.shared_state["long_term_profile"] = profile
            # 3) 中期记忆 → 给 tutor 做个性化推题参考
            mid = self.medium_term.context_for(ctx.user_id)
            ctx.shared_state["medium_term_context"] = mid
        return ModuleResult(
            success=True,
            data={
                "memory_written": self.writer is not None or bool(ctx.user_id),
                "short_term_size": len(self.short_term._store.get(ctx.user_id, ())) if ctx.user_id else 0,
                "long_term_profile": ctx.shared_state.get("long_term_profile", {}),
                "medium_term_context": ctx.shared_state.get("medium_term_context", {}),
            },
        )


class EvaluationModule:
    """结果评估模块：把 trace 标记为成功 / 失败，输出端到端指标（任务 1.5）。"""

    name = "evaluation"

    async def run(self, ctx: Context) -> ModuleResult:
        # 评估打点统一在 orchestrator.run 末尾 finalize
        return ModuleResult(success=True, data={"evaluation": "pending_finalize"})


# ---------------------------------------------------------------------------
# Module 工厂
# ---------------------------------------------------------------------------


def default_modules(
    sub_agent_registry: dict[str, Any] | None = None,
) -> dict[str, Module]:
    """返回 5 大模块的默认实例，业务方可按需覆盖。"""
    return {
        "planning": PlanningModule(),
        "decision": DecisionModule(),
        "tool_call": ToolCallModule(registry=sub_agent_registry or {}),
        "memory": MemoryModule(),
        "evaluation": EvaluationModule(),
    }


async def run_module(name: str, module: Module, ctx: Context) -> ModuleResult:
    """统一执行入口：包埋点 + 异常捕获。"""
    step = StepRecord(
        module=name,
        started_at=__import__("time").time(),
        inputs={"user_input_preview": ctx.user_input[:200]},
    )
    try:
        result = await module.run(ctx)
        step.success = result.success
        step.outputs = result.data
        if not result.success:
            step.error = result.error
        return result
    except Exception as e:  # noqa: BLE001
        step.success = False
        step.error = repr(e)
        return ModuleResult(success=False, error=repr(e))
    finally:
        import time
        step.ended_at = time.time()
        ctx.trace.add_step(step)
