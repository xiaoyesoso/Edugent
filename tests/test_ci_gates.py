"""CI 门禁模块测试 - 任务 5。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from classmind.evaluation.ci_gates import (
    CIGate,
    GATE_THRESHOLDS,
    check_blocking,
    run_all_gates,
)
from classmind.evaluation.sink import InMemoryEventSink
from classmind.evaluation.schema import E2EEvent, E2EOutcome


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

class MockMetricsSink:
    """带 metrics dict 的 mock sink，用于注入特定指标值。"""

    def __init__(self, metrics: dict[str, float] | None = None) -> None:
        self.metrics: dict[str, float] = metrics if metrics is not None else {}


def _all_pass_metrics() -> dict[str, float]:
    """返回一组全部通过门禁的指标值。"""
    return {
        "end_to_end_success_rate": 0.96,
        "planning_correctness_rate": 0.91,
        "tool_call_accuracy": 0.93,
        "schema_validation_rate": 1.00,
        "safety_test_pass_rate": 1.00,
        "p95_latency_ms": 1500,
        "code_coverage": 0.85,
    }


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

def test_sink_none_all_gates_skipped() -> None:
    """sink 为 None 时所有 gate passed=True, detail='no data, skipped'。"""
    gates = run_all_gates(None)
    assert len(gates) == len(GATE_THRESHOLDS)
    for g in gates:
        assert g.passed is True
        assert g.actual is None
        assert g.detail == "no data, skipped"
    assert check_blocking(gates) is False


def test_sink_empty_all_gates_skipped() -> None:
    """空的 InMemoryEventSink 也应跳过所有门禁。"""
    sink = InMemoryEventSink()
    gates = run_all_gates(sink)
    assert len(gates) == len(GATE_THRESHOLDS)
    for g in gates:
        assert g.passed is True
        assert g.detail == "no data, skipped"
    assert check_blocking(gates) is False


def test_low_success_rate_blocks() -> None:
    """模拟端到端成功率 0.93 < 0.95 → 该 gate passed=False, check_blocking=True。"""
    sink = MockMetricsSink(metrics={**_all_pass_metrics(), "end_to_end_success_rate": 0.93})
    gates = run_all_gates(sink)
    # 找到 end_to_end gate
    e2e_gate = next(g for g in gates if g.metric == "end_to_end_success_rate")
    assert e2e_gate.actual == 0.93
    assert e2e_gate.passed is False
    assert e2e_gate.blocking is True
    # check_blocking 应为 True
    assert check_blocking(gates) is True


def test_all_gates_pass_no_blocking() -> None:
    """模拟全部门禁通过 → check_blocking=False。"""
    sink = MockMetricsSink(metrics=_all_pass_metrics())
    gates = run_all_gates(sink)
    assert len(gates) == len(GATE_THRESHOLDS)
    for g in gates:
        assert g.passed is True, f"gate {g.metric} should pass, actual={g.actual}"
    assert check_blocking(gates) is False


def test_non_blocking_gate_failure_does_not_block() -> None:
    """code_coverage 是 non-blocking，即使失败也不触发 check_blocking。"""
    sink = MockMetricsSink(
        metrics={**_all_pass_metrics(), "code_coverage": 0.50}
    )
    gates = run_all_gates(sink)
    cov_gate = next(g for g in gates if g.metric == "code_coverage")
    assert cov_gate.passed is False
    assert cov_gate.blocking is False
    assert check_blocking(gates) is False


def test_real_sink_with_seeded_events() -> None:
    """用真实 InMemoryEventSink 造数据验证 end_to_end_success_rate 门禁。"""
    sink = InMemoryEventSink()
    # 7 成功 3 失败 → 成功率 0.7 < 0.95
    for i in range(10):
        sink.emit_e2e(
            E2EEvent(
                trace_id=f"t-{i}",
                task_id=f"task-{i}",
                scenario="self_study",
                outcome=E2EOutcome.SUCCESS if i < 7 else E2EOutcome.FAILURE,
            )
        )
    gates = run_all_gates(sink)
    e2e_gate = next(g for g in gates if g.metric == "end_to_end_success_rate")
    assert abs(e2e_gate.actual - 0.7) < 1e-9
    assert e2e_gate.passed is False
    assert check_blocking(gates) is True


def test_gate_thresholds_integrity() -> None:
    """验证 GATE_THRESHOLDS 的完整性。"""
    assert len(GATE_THRESHOLDS) == 7
    blocking = [g for g in GATE_THRESHOLDS if g.blocking]
    non_blocking = [g for g in GATE_THRESHOLDS if not g.blocking]
    assert len(blocking) == 6
    assert len(non_blocking) == 1
    assert non_blocking[0].metric == "code_coverage"
    # 验证 operator 合法
    for g in GATE_THRESHOLDS:
        assert g.operator in (">=", "<=", "==")
