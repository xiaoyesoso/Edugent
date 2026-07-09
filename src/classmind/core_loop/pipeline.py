"""编排形式 - 任务 1.3。

将模块按「顺序、并发、回退」三种形式组合，对应 spec Requirement「编排形式」。

- Sequential：按模块顺序执行，前一步失败则中断。
- Parallel：并发执行多个模块（用于独立查询场景，例如同时调用多个知识库）。
- Fallback：主模块失败时回退到备用模块（用于教师画像 data agent 与 codex 适配的 5% 对照场景）。

每种编排形式都返回 `ModuleResult`，并支持与 `run_module` 配合记录 trace。
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from classmind.core_loop.modules import (
    Context,
    Module,
    ModuleResult,
    run_module,
)


# ---------------------------------------------------------------------------
# 1) Sequential
# ---------------------------------------------------------------------------


@dataclass
class Sequential:
    """顺序执行：[m1, m2, m3, ...]；任一失败则终止。"""
    modules: list[Module]
    name: str = "sequential"

    async def run(self, ctx: Context) -> ModuleResult:
        outputs: dict[str, Any] = {}
        for m in self.modules:
            r = await run_module(m.name, m, ctx)
            outputs[m.name] = r.data
            if not r.success:
                return ModuleResult(
                    success=False,
                    error=f"{m.name} failed: {r.error}",
                    data=outputs,
                )
        return ModuleResult(success=True, data=outputs)


# ---------------------------------------------------------------------------
# 2) Parallel
# ---------------------------------------------------------------------------


@dataclass
class Parallel:
    """并发执行：所有模块独立调用，全部成功才视为成功。

    适用：同时查多个知识库 / 同时调多个独立 Sub Agent。
    """
    modules: list[Module]
    name: str = "parallel"

    async def run(self, ctx: Context) -> ModuleResult:
        tasks = [run_module(m.name, m, ctx) for m in self.modules]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        outputs: dict[str, Any] = {}
        errors: list[str] = []
        for m, r in zip(self.modules, results):
            if isinstance(r, Exception):
                errors.append(f"{m.name}: {r!r}")
                outputs[m.name] = {"error": repr(r)}
            elif not r.success:
                errors.append(f"{m.name}: {r.error}")
                outputs[m.name] = r.data
            else:
                outputs[m.name] = r.data

        return ModuleResult(
            success=len(errors) == 0,
            data=outputs,
            error="; ".join(errors) if errors else None,
        )


# ---------------------------------------------------------------------------
# 3) Fallback
# ---------------------------------------------------------------------------


@dataclass
class Fallback:
    """主备回退：先尝试 primary，成功即返回；失败时尝试 fallback。

    适用：教师画像 data agent 跑 agentscope 2.0 适配，差距 > 5% 时回退到 codex（spec agent-runtime）。
    """
    primary: Module
    fallback: Module
    name: str = "fallback"

    async def run(self, ctx: Context) -> ModuleResult:
        r = await run_module(self.primary.name, self.primary, ctx)
        if r.success:
            return ModuleResult(
                success=True,
                data={"used": self.primary.name, "result": r.data},
            )
        # 主失败 → 备
        fb = await run_module(self.fallback.name, self.fallback, ctx)
        if not fb.success:
            return ModuleResult(
                success=False,
                error=(
                    f"primary({self.primary.name}) failed: {r.error}; "
                    f"fallback({self.fallback.name}) failed: {fb.error}"
                ),
                data={"primary": r.data, "fallback": fb.data},
            )
        return ModuleResult(
            success=True,
            data={
                "used": self.fallback.name,
                "primary_error": r.error,
                "result": fb.data,
            },
        )


# ---------------------------------------------------------------------------
# 4) Loop (重试；可与 Sequential 组合)
# ---------------------------------------------------------------------------


@dataclass
class Loop:
    """重试执行：执行 inner 直到成功或达到 max_retries。"""
    inner: Module
    max_retries: int = 1
    name: str = "loop"

    async def run(self, ctx: Context) -> ModuleResult:
        last_error = None
        for _ in range(self.max_retries + 1):
            r = await run_module(self.inner.name, self.inner, ctx)
            if r.success:
                return r
            last_error = r.error
        return ModuleResult(
            success=False,
            error=f"failed after {self.max_retries + 1} attempts: {last_error}",
        )


# ---------------------------------------------------------------------------
# Pipeline 工厂
# ---------------------------------------------------------------------------


def make_self_study_pipeline(
    sub_agent_modules: dict[str, Module],
    memory_module: Module | None = None,
    evaluation_module: Module | None = None,
) -> Sequential:
    """自学 App 的端到端编排模板：解析 → 检索 → 推题/讲题 → 记忆 → 评估。

    对应 spec Scenario「在自学 App 中编排一次解题流程」。
    """
    sequence: list[Module] = [
        sub_agent_modules["question_parser"],
        sub_agent_modules["knowledge_graph"],
        sub_agent_modules["tutor"],
    ]
    if memory_module is not None:
        sequence.append(memory_module)
    if evaluation_module is not None:
        sequence.append(evaluation_module)
    return Sequential(modules=sequence)


