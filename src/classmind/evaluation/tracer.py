"""评估埋点 - 任务 1.5 的最小实现（满足任务 1.4 demo 需要的打点）。

完整能力（端到端看板 / 告警 / 周报）见 OpenSpec 任务 2.1~2.6，由阶段二落地。
本模块提供：
- TraceRecorder：按 trace_id 记录每个 module / sub_agent 的起止、结果、时延、错误。
- evaluate_end_to_end：判断一次 Orchestrator 任务是否端到端成功。
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StepRecord:
    """单步执行记录（对应 spec Requirement 过程指标）。"""
    module: str
    started_at: float
    ended_at: float | None = None
    success: bool | None = None
    error: str | None = None
    inputs: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0

    @property
    def latency_ms(self) -> float:
        if self.ended_at is None:
            return 0.0
        return (self.ended_at - self.started_at) * 1000.0


@dataclass
class Trace:
    """一次端到端任务的完整 trace。"""
    trace_id: str
    scenario: str  # "self_study" | "generic"
    user_id: str | None
    started_at: float
    ended_at: float | None = None
    success: bool | None = None
    steps: list[StepRecord] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_step(self, step: StepRecord) -> None:
        self.steps.append(step)

    def finalize(self, success: bool) -> None:
        self.ended_at = time.time()
        self.success = success


class TraceRecorder:
    """Trace 工厂 - 每次 Orchestrator.run 生成一个新 Trace。"""

    def __init__(self, scenario: str, user_id: str | None = None) -> None:
        self.scenario = scenario
        self.user_id = user_id

    def start_trace(self) -> Trace:
        return Trace(
            trace_id=str(uuid.uuid4()),
            scenario=self.scenario,
            user_id=self.user_id,
            started_at=time.time(),
        )


def evaluate_end_to_end(trace: Trace) -> bool:
    """判断是否端到端成功：所有 step 成功 + 整体未在回退中失败。"""
    if not trace.steps:
        return False
    return all(step.success for step in trace.steps) and trace.success is not False
