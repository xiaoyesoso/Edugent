"""评估模块自测：跑一次端到端 + 聚合 + 告警 + 周报。"""
import asyncio

from classmind.evaluation import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    StepEvent,
    StepKind,
    StepStatus,
    check_sub_agent_alerts,
    classify_error,
    generate_weekly_report,
    get_sink,
    reset_sink,
    now_ts,
)


def seed_data() -> None:
    """塞 10 条 e2e + 一些 step 事件，覆盖成功 / 失败 / Top 原因 / 告警。"""
    sink = get_sink()
    now = now_ts()

    # 8 个 Sub Agent × ~10 step + 1 e2e each
    sub_agents = ["question_parser", "knowledge_graph", "tutor"]
    for i in range(8):
        success = i % 5 != 0  # 第 5、10 个失败
        outcome = E2EOutcome.SUCCESS if success else E2EOutcome.FAILURE
        trace_id = f"trace-{i:03d}"
        sink.emit_e2e(
            E2EEvent(
                trace_id=trace_id,
                task_id=f"task-{i:03d}",
                scenario="self_study",
                user_id=f"u-{i % 3}",
                outcome=outcome,
                started_at=now - (8 - i) * 60,
                ended_at=now - (8 - i) * 60 + 3,
                duration_ms=3000,
                sub_agents_used=sub_agents,
                step_count=len(sub_agents),
                failure_category=(
                    classify_error("llm_call_failed: timeout")
                    if not success
                    else None
                ),
                error=None if success else "llm_call_failed: timeout",
            )
        )
        # step events for each sub agent
        for sa in sub_agents:
            sa_success = success and (sa != "tutor" or i % 4 != 0)
            sa_status = StepStatus.OK if sa_success else StepStatus.FAILURE
            sink.emit_step(
                StepEvent(
                    trace_id=trace_id,
                    kind=StepKind.SUB_AGENT,
                    name=sa,
                    status=sa_status,
                    started_at=now - (8 - i) * 60,
                    ended_at=now - (8 - i) * 60 + 1,
                    duration_ms=1000 if sa != "tutor" else 1500,
                    tokens_in=120,
                    tokens_out=60,
                    error=None if sa_success else "llm_call_failed: timeout",
                    failure_category=(
                        classify_error("llm_call_failed: timeout")
                        if not sa_success
                        else None
                    ),
                )
            )

    # 给 tutor 制造大量失败，确保 < 95% 告警
    for i in range(8, 15):
        trace_id = f"trace-{i:03d}"
        sink.emit_e2e(
            E2EEvent(
                trace_id=trace_id,
                task_id=f"task-{i:03d}",
                scenario="self_study",
                user_id=f"u-{i % 3}",
                outcome=E2EOutcome.FAILURE,
                started_at=now - (20 - i) * 60,
                ended_at=now - (20 - i) * 60 + 3,
                duration_ms=3000,
                sub_agents_used=sub_agents,
                failure_category=FailureCategory.JSON_PARSE,
                error="json_parse_failed: bad format",
            )
        )
        for sa in sub_agents:
            sa_success = sa != "tutor"
            sink.emit_step(
                StepEvent(
                    trace_id=trace_id,
                    kind=StepKind.SUB_AGENT,
                    name=sa,
                    status=StepStatus.OK if sa_success else StepStatus.FAILURE,
                    started_at=now - (20 - i) * 60,
                    ended_at=now - (20 - i) * 60 + 1,
                    duration_ms=1500,
                    error=None if sa_success else "json_parse_failed",
                    failure_category=(
                        None if sa_success else FailureCategory.JSON_PARSE
                    ),
                )
            )


def main() -> None:
    reset_sink()
    seed_data()
    sink = get_sink()

    print("== aggregate_success_rate ==")
    print(sink.aggregate_success_rate())

    print("\n== top_failure_reasons ==")
    for x in sink.top_failure_reasons(n=5):
        print("  ", x)

    print("\n== sub_agent_metrics ==")
    for x in sink.sub_agent_metrics():
        print("  ", x)

    print("\n== check_sub_agent_alerts (threshold 0.95) ==")
    for t in check_sub_agent_alerts(sink):
        print(f"  [{t.ticket_id}] {t.sub_agent}: {t.success_rate:.2%} sample={t.sample_size}")

    print("\n== get_trace(trace-001) ==")
    import json
    print(json.dumps(sink.get_trace("trace-001"), ensure_ascii=False, indent=2)[:600])

    print("\n== generate_weekly_report ==")
    report = generate_weekly_report(sink)
    print(report["summary"])


if __name__ == "__main__":
    main()
