"""单元测试 - 验证任务 1.2~1.4 在无 API Key 时跑通 mock 路径。"""
from __future__ import annotations

import asyncio

import pytest

import classmind
from classmind.core_loop.orchestrator import Orchestrator
from classmind.core_loop.pipeline import (
    Fallback,
    Parallel,
    Sequential,
)
from classmind.core_loop.modules import (
    Context,
    Module,
    ModuleResult,
    PlanningModule,
    run_module,
)
from classmind.demo.self_study import build_self_study_orchestrator
from classmind.evaluation.tracer import TraceRecorder, evaluate_end_to_end
from classmind.runtime.llm import create_chat_model


def test_orchestrator_exports() -> None:
    """任务 1.2：模块与编排类都从 classmind 顶层可导出。"""
    for n in [
        "Context",
        "PlanningModule",
        "Sequential",
        "Fallback",
        "Parallel",
        "Orchestrator",
    ]:
        assert hasattr(classmind, n), n


def test_llm_factory_auto_mock() -> None:
    """无 API Key 时回退 mock（有 Key 时切到 dashscope，此处显式 mock 跑回归）。"""
    model = create_chat_model(backend="mock")
    assert model is not None
    # mock 后端在响应时返回 ChatResponse
    resp = asyncio.run(model([{"role": "user", "content": "解析题目"}]))
    text = getattr(resp, "text", None) or getattr(resp, "content", "")
    assert "knowledge_points" in text or "mock-llm" in text


def test_self_study_demo_end_to_end() -> None:
    """任务 1.4：自学 App demo 端到端跑通（mock LLM）。"""
    model = create_chat_model(backend="mock")
    orch = build_self_study_orchestrator(model=model)
    result = asyncio.run(orch.run(user_input="解方程 2x + 5 = 13"))
    assert result.success, f"demo failed: {result.error}"
    assert "trace_id" in result.data
    trace = result.data["trace"]
    # 5 个 step：3 sub-agent + memory + evaluation
    assert len(trace.steps) >= 3
    assert evaluate_end_to_end(trace) is True


def test_sequential_fallback_pipeline() -> None:
    """任务 1.3：顺序 + 回退组合。"""

    class AlwaysFail(Module):
        name = "always_fail"

        async def run(self, ctx: Context) -> ModuleResult:
            return ModuleResult(success=False, error="boom")

    class AlwaysOK(Module):
        name = "always_ok"

        async def run(self, ctx: Context) -> ModuleResult:
            return ModuleResult(success=True, data={"ok": True})

    fb = Fallback(primary=AlwaysFail(), fallback=AlwaysOK())
    seq = Sequential(modules=[fb, AlwaysOK()])
    recorder = TraceRecorder(scenario="test")
    trace = recorder.start_trace()
    ctx = Context(user_input="x", scenario="test", trace=trace)
    result = asyncio.run(seq.run(ctx))
    assert result.success
    # 至少 3 步：always_fail / always_ok(fb) / always_ok(seq)
    assert len(trace.steps) >= 3


def test_parallel_runs_all() -> None:
    """任务 1.3：并发执行所有模块。"""

    class Counter(Module):
        def __init__(self, n: str) -> None:
            self.name = n

        async def run(self, ctx: Context) -> ModuleResult:
            return ModuleResult(success=True, data={"n": self.name})

    par = Parallel(modules=[Counter("a"), Counter("b"), Counter("c")])
    recorder = TraceRecorder(scenario="test")
    trace = recorder.start_trace()
    ctx = Context(user_input="x", scenario="test", trace=trace)
    result = asyncio.run(par.run(ctx))
    assert result.success
    assert "a" in result.data and "b" in result.data and "c" in result.data
