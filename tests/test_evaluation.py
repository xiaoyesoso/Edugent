"""评估模块单元测试 - 任务 1.5 / 2.1~2.6。"""
from __future__ import annotations

from classmind.evaluation import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    InMemoryEventSink,
    MetricQuery,
    PromptSnapshot,
    StepEvent,
    StepKind,
    StepStatus,
    SUCCESS_THRESHOLD,
    check_sub_agent_alerts,
    classify_error,
    generate_weekly_report,
    get_sink,
    now_ts,
    reset_sink,
)


def _seed(sink: InMemoryEventSink) -> None:
    now = now_ts()
    # 10 个 trace，5 成功 5 失败
    for i in range(10):
        success = i % 2 == 0
        sink.emit_e2e(
            E2EEvent(
                trace_id=f"t-{i}",
                task_id=f"task-{i}",
                scenario="self_study",
                outcome=E2EOutcome.SUCCESS if success else E2EOutcome.FAILURE,
                started_at=now - (10 - i),
                ended_at=now - (10 - i) + 1,
                duration_ms=1000,
                sub_agents_used=["question_parser", "tutor"],
                failure_category=None if success else FailureCategory.JSON_PARSE,
                error=None if success else "json_parse_failed: bad format",
            )
        )
        for sa in ("question_parser", "tutor"):
            sink.emit_step(
                StepEvent(
                    trace_id=f"t-{i}",
                    kind=StepKind.SUB_AGENT,
                    name=sa,
                    status=StepStatus.OK if success else StepStatus.FAILURE,
                    started_at=now - (10 - i),
                    ended_at=now - (10 - i) + 1,
                    duration_ms=500,
                    error=None if success else "json_parse_failed",
                    failure_category=None if success else FailureCategory.JSON_PARSE,
                )
            )


def test_schema_dataclass_roundtrip() -> None:
    e = E2EEvent(trace_id="x", scenario="self_study")
    d = e.to_dict()
    assert d["trace_id"] == "x"
    assert d["outcome"] == "success"
    assert d["failure_category"] is None


def test_classify_error() -> None:
    assert classify_error("llm_call_failed: timeout") == FailureCategory.LLM_ERROR
    assert classify_error("json_parse_failed: bad") == FailureCategory.JSON_PARSE
    assert classify_error("no_knowledge_points") == FailureCategory.KG_NOT_FOUND
    assert classify_error("random") == FailureCategory.UNKNOWN
    assert classify_error(None) == FailureCategory.UNKNOWN


def test_prompt_snapshot() -> None:
    p = PromptSnapshot(hash="abc", template="tpl", excerpt="excerpt", input_tokens=10)
    d = p.to_dict()
    assert d["hash"] == "abc" and d["input_tokens"] == 10


def test_aggregate_success_rate() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    r = sink.aggregate_success_rate()
    assert r["total"] == 10
    assert r["success"] == 5
    assert abs(r["success_rate"] - 0.5) < 1e-9


def test_top_failure_reasons() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    top = sink.top_failure_reasons(n=3)
    assert top
    assert top[0]["category"] == "json_parse"
    assert top[0]["count"] == 5


def test_sub_agent_metrics() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    metrics = {m["name"]: m for m in sink.sub_agent_metrics()}
    # 5 成功 / 5 失败 = 50%
    for name in ("question_parser", "tutor"):
        assert abs(metrics[name]["success_rate"] - 0.5) < 1e-9
        assert metrics[name]["total"] == 10
        assert metrics[name]["avg_duration_ms"] >= 0


def test_sub_agent_alerts() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    alerts = check_sub_agent_alerts(sink)
    # 两个 sub agent 成功率 50% < 95%，应出 2 张工单
    names = {a.sub_agent for a in alerts}
    assert names == {"question_parser", "tutor"}
    assert all(a.threshold == SUCCESS_THRESHOLD for a in alerts)


def test_get_trace() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    trace = sink.get_trace("t-3")
    assert trace["trace_id"] == "t-3"
    assert len(trace["e2e"]) == 1
    assert len(trace["steps"]) == 2
    # step 按 started_at 排序
    ts_list = [s["started_at"] for s in trace["steps"]]
    assert ts_list == sorted(ts_list)


def test_weekly_report_shape() -> None:
    reset_sink()
    sink = get_sink()
    _seed(sink)
    report = generate_weekly_report(sink)
    assert "summary" in report
    assert "period" in report
    assert report["e2e"]["total"] == 10
    # 周报摘要必须含关键段落
    for seg in ("## Sub Agent 明细", "## Top 失败原因", "## 告警"):
        assert seg in report["summary"]


def test_query_with_window() -> None:
    reset_sink()
    sink = get_sink()
    now = now_ts()
    sink.emit_e2e(
        E2EEvent(
            trace_id="old",
            started_at=now - 86400 * 30,
            scenario="self_study",
        )
    )
    sink.emit_e2e(
        E2EEvent(
            trace_id="new",
            started_at=now,
            scenario="self_study",
        )
    )
    q = MetricQuery(start_ts=now - 60, end_ts=now + 60)
    res = sink.query_e2e(q)
    assert {e.trace_id for e in res} == {"new"}
