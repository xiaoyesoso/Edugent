"""ClassMind 测试套件共享 fixture 与 helper。

约定：
- 任何需要「干净内存 sink」的单测请用 `clean_sink` fixture。
- 任何需要「mock ChatModel」跑 Sub Agent 的请用 `mock_model`。
- 任何需要「按场景造 1 条 e2e 事件」的请用 `make_e2e_event` / `make_step_event`。
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable

import pytest

import classmind
from classmind.core_loop.modules import (
    Context,
    Module,
    ModuleResult,
    Trace,
)
from classmind.evaluation import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    InMemoryEventSink,
    PromptSnapshot,
    StepEvent,
    StepKind,
    StepStatus,
    now_ts,
    reset_sink,
)
from classmind.runtime.llm import MockChatModel


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def clean_sink() -> InMemoryEventSink:
    """每次都 reset，避免跨测试污染。"""
    reset_sink()
    return get_sink()  # type: ignore[name-defined]


def get_sink() -> InMemoryEventSink:
    from classmind.evaluation.sink import get_sink as _get_sink

    return _get_sink()


@pytest.fixture
def mock_model() -> MockChatModel:
    """返回 MockChatModel（按 prompt 关键字规则返回 JSON）。"""
    return MockChatModel(model_name="mock-llm-test")


@pytest.fixture
def make_context() -> Callable[..., Context]:
    """工厂：make_context(user_input, scenario, shared_state) → Context。"""

    def _factory(
        user_input: str = "解方程 2x + 5 = 13",
        scenario: str = "self_study",
        shared_state: dict[str, Any] | None = None,
        user_id: str | None = None,
    ) -> Context:
        trace = Trace(
            trace_id=f"trace-{uuid.uuid4().hex[:8]}",
            scenario=scenario,
            user_id=user_id,
            started_at=now_ts(),
        )
        return Context(
            user_input=user_input,
            scenario=scenario,
            trace=trace,
            shared_state=shared_state or {},
            user_id=user_id,
        )

    return _factory


@pytest.fixture
def make_e2e_event() -> Callable[..., E2EEvent]:
    def _factory(
        trace_id: str | None = None,
        outcome: E2EOutcome = E2EOutcome.SUCCESS,
        scenario: str = "self_study",
        user_id: str | None = "u-1",
        failure_category: FailureCategory | None = None,
        error: str | None = None,
        started_at: float | None = None,
        duration_ms: int = 1000,
        sub_agents: list[str] | None = None,
    ) -> E2EEvent:
        tid = trace_id or f"trace-{uuid.uuid4().hex[:8]}"
        started = started_at or now_ts()
        return E2EEvent(
            trace_id=tid,
            task_id=tid,
            scenario=scenario,
            user_id=user_id,
            outcome=outcome,
            started_at=started,
            ended_at=started + duration_ms / 1000.0,
            duration_ms=duration_ms,
            sub_agents_used=sub_agents or ["question_parser", "knowledge_graph", "tutor"],
            failure_category=failure_category,
            error=error,
        )

    return _factory


@pytest.fixture
def make_step_event() -> Callable[..., StepEvent]:
    def _factory(
        trace_id: str | None = None,
        name: str = "question_parser",
        kind: StepKind = StepKind.SUB_AGENT,
        status: StepStatus = StepStatus.OK,
        failure_category: FailureCategory | None = None,
        error: str | None = None,
        duration_ms: int = 500,
    ) -> StepEvent:
        tid = trace_id or f"trace-{uuid.uuid4().hex[:8]}"
        started = now_ts()
        return StepEvent(
            trace_id=tid,
            kind=kind,
            name=name,
            status=status,
            started_at=started,
            ended_at=started + duration_ms / 1000.0,
            duration_ms=duration_ms,
            error=error,
            failure_category=failure_category,
        )

    return _factory


# ---------------------------------------------------------------------------
# 模块自定义 helper（避免重复样板）
# ---------------------------------------------------------------------------


class EchoModule:
    """最小可执行 Module：把 ctx 名字写到 result.data['echoed']。"""

    def __init__(self, name: str = "echo", fail: bool = False) -> None:
        self.name = name
        self.fail = fail

    async def run(self, ctx: Context) -> ModuleResult:
        if self.fail:
            return ModuleResult(success=False, error="boom")
        return ModuleResult(
            success=True,
            data={"echoed": self.name, "input": ctx.user_input},
        )


class RecorderModule:
    """记录每次调用次数，方便测试并发 / 重试。"""

    def __init__(self, name: str = "rec") -> None:
        self.name = name
        self.calls = 0

    async def run(self, ctx: Context) -> ModuleResult:
        self.calls += 1
        return ModuleResult(success=True, data={"calls": self.calls})


def assert_classmind_api_surface() -> None:
    """验证 OpenSpec 对外暴露的核心类型都能从 classmind 顶层导入。"""
    required = [
        "Context",
        "PlanningModule",
        "Sequential",
        "Fallback",
        "Parallel",
        "Orchestrator",
    ]
    for n in required:
        assert hasattr(classmind, n), f"classmind 顶层缺失 {n!r}"
