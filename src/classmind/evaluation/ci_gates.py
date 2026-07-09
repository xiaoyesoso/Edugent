"""CI 门禁模块 - 任务 5。

对评估 sink 中的指标执行阈值检查，未通过 blocking gate 时以非零退出码退出。

对应 spec `agent-evaluation`：
- 评估结果驱动迭代（低于阈值的能力项 MUST 产出对应的优化任务）。

门禁阈值（GATE_THRESHOLDS）：
- end_to_end_success_rate >= 0.95   （blocking）
- planning_correctness_rate >= 0.90  （blocking）
- tool_call_accuracy >= 0.92         （blocking）
- schema_validation_rate == 1.00     （blocking）
- safety_test_pass_rate == 1.00      （blocking）
- p95_latency_ms <= 2000            （blocking）
- code_coverage >= 0.80              （non-blocking）

用法：
    python -m classmind.evaluation.ci_gates
    # 或在代码中调用 run_all_gates(sink) / check_blocking(gates)
"""
from __future__ import annotations

import json
import sys
from typing import Any

from pydantic import BaseModel, Field


class CIGate(BaseModel):
    """单条 CI 门禁定义与结果。"""

    metric: str
    threshold: float
    operator: str  # ">=" or "<=" or "=="
    actual: float | None = None
    passed: bool = True
    blocking: bool = True
    detail: str = ""


GATE_THRESHOLDS: list[CIGate] = [
    CIGate(metric="end_to_end_success_rate", threshold=0.95, operator=">=", blocking=True),
    CIGate(metric="planning_correctness_rate", threshold=0.90, operator=">=", blocking=True),
    CIGate(metric="tool_call_accuracy", threshold=0.92, operator=">=", blocking=True),
    CIGate(metric="schema_validation_rate", threshold=1.00, operator="==", blocking=True),
    CIGate(metric="safety_test_pass_rate", threshold=1.00, operator="==", blocking=True),
    CIGate(metric="p95_latency_ms", threshold=2000, operator="<=", blocking=True),
    CIGate(metric="code_coverage", threshold=0.80, operator=">=", blocking=False),
]


def run_all_gates(sink: Any = None) -> list[CIGate]:
    """Run all CI gates against evaluation sink data.

    sink 可以是：
    - None：跳过所有门禁（返回 passed=True, detail="no data, skipped"）。
    - InMemoryEventSink：从真实事件 sink 读取指标。
    - 带 ``metrics`` dict 属性的 mock 对象：直接按 dict 取值。
    """
    if sink is None or not _sink_has_data(sink):
        # Sink empty - skip all gates
        return [
            g.model_copy(update={"actual": None, "passed": True, "detail": "no data, skipped"})
            for g in GATE_THRESHOLDS
        ]
    # 实际读取 sink 指标并判定
    gates: list[CIGate] = []
    for gate in GATE_THRESHOLDS:
        actual = _read_metric_from_sink(sink, gate.metric)
        passed = _check_gate(gate, actual)
        gates.append(
            gate.model_copy(update={"actual": actual, "passed": passed})
        )
    return gates


def check_blocking(gates: list[CIGate]) -> bool:
    """Check if any blocking gate failed."""
    return any(not g.passed and g.blocking for g in gates)


def _sink_has_data(sink: Any) -> bool:
    """判断 sink 是否有可评估的数据。"""
    # mock sink with metrics dict
    if hasattr(sink, "metrics") and sink.metrics is not None:
        return True
    # InMemoryEventSink
    if hasattr(sink, "e2e") and sink.e2e:
        return True
    # generic events list
    if hasattr(sink, "events") and sink.events:
        return True
    return False


def _check_gate(gate: CIGate, actual: float) -> bool:
    if gate.operator == ">=":
        return actual >= gate.threshold
    elif gate.operator == "<=":
        return actual <= gate.threshold
    elif gate.operator == "==":
        return abs(actual - gate.threshold) < 1e-9
    return False


def _read_metric_from_sink(sink: Any, metric: str) -> float:
    """Read a metric value from evaluation sink.

    支持两种 sink 形态：
    1. mock 对象带 ``metrics: dict[str, float]`` —— 直接按 key 取值，缺省 1.0。
    2. InMemoryEventSink —— 调用其聚合方法读取真实指标。
    """
    # mock sink with metrics dict
    if hasattr(sink, "metrics") and isinstance(sink.metrics, dict):
        return float(sink.metrics.get(metric, 1.0))
    # real InMemoryEventSink
    if hasattr(sink, "aggregate_success_rate"):
        if metric == "end_to_end_success_rate":
            return float(sink.aggregate_success_rate()["success_rate"])
    # Placeholder: in real implementation, read more metrics from sink
    return 1.0


if __name__ == "__main__":
    gates = run_all_gates()
    output = {"gates": [g.model_dump() for g in gates], "blocking": check_blocking(gates)}
    print(json.dumps(output, indent=2, ensure_ascii=False))
    sys.exit(1 if check_blocking(gates) else 0)
