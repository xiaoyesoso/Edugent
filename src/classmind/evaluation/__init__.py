"""评估模块入口。

注意：避免在模块顶层 import `instrumentation`，否则会与
`classmind.core_loop.modules` 形成循环导入。需要时按需 import 或调用
`classmind.evaluation.instrumentation.run_with_evaluation(...)`。
"""
from classmind.evaluation.reports import (
    AlertTicket,
    SUCCESS_THRESHOLD,
    check_sub_agent_alerts,
    generate_weekly_report,
)
from classmind.evaluation.schema import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    MetricQuery,
    PromptSnapshot,
    StepEvent,
    StepKind,
    StepStatus,
)
from classmind.evaluation.sink import (
    InMemoryEventSink,
    classify_error,
    get_sink,
    now_ts,
    reset_sink,
)


def __getattr__(name: str):
    """延迟导入 instrumentation，避免与 core_loop.modules 循环。"""
    if name in ("instrument_sub_agent", "run_with_evaluation"):
        from classmind.evaluation import instrumentation

        return getattr(instrumentation, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "E2EEvent",
    "E2EOutcome",
    "FailureCategory",
    "MetricQuery",
    "PromptSnapshot",
    "StepEvent",
    "StepKind",
    "StepStatus",
    "InMemoryEventSink",
    "get_sink",
    "reset_sink",
    "classify_error",
    "now_ts",
    "AlertTicket",
    "SUCCESS_THRESHOLD",
    "check_sub_agent_alerts",
    "generate_weekly_report",
    "instrument_sub_agent",
    "run_with_evaluation",
]
