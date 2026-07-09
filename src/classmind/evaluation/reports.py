"""评估模块 - 任务 2.5 阈值告警 + 任务 2.6 周报生成。

阈值告警：某 Sub Agent 在指定窗口（默认 7 天）内成功率 < 95% 自动创建工单。
周报生成：聚合上周数据，给出自然语言摘要。

阶段二先以函数 + 输出 dict 形式呈现（不接外部工单系统 / 邮件），接口稳定后
再换 IM / 邮件发送器。
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from classmind.evaluation.schema import MetricQuery
from classmind.evaluation.sink import InMemoryEventSink


SUCCESS_THRESHOLD = 0.95


@dataclass
class AlertTicket:
    ticket_id: str
    sub_agent: str
    window: str
    success_rate: float
    threshold: float
    sample_size: int
    created_at: float
    payload: dict


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def check_sub_agent_alerts(
    sink: InMemoryEventSink,
    threshold: float = SUCCESS_THRESHOLD,
    window: str = "7d",
) -> list[AlertTicket]:
    """返回所有低于阈值的 Sub Agent 工单。"""
    q = MetricQuery()
    tickets: list[AlertTicket] = []
    for m in sink.sub_agent_metrics(q):
        if m["total"] == 0:
            continue
        if m["success_rate"] < threshold:
            tickets.append(
                AlertTicket(
                    ticket_id=f"alert-{m['name']}-{int(_utc_now().timestamp())}",
                    sub_agent=m["name"],
                    window=window,
                    success_rate=m["success_rate"],
                    threshold=threshold,
                    sample_size=m["total"],
                    created_at=_utc_now().timestamp(),
                    payload=m,
                )
            )
    return tickets


def generate_weekly_report(sink: InMemoryEventSink) -> dict:
    """生成上周评估周报（结构化 + 文字摘要）。"""
    e2e = sink.aggregate_success_rate()
    top_fail = sink.top_failure_reasons(n=5)
    sub_metrics = sink.sub_agent_metrics()
    alerts = check_sub_agent_alerts(sink)

    period_start, period_end = _last_week_range()

    headline = (
        f"上周（{period_start.date()} ~ {period_end.date()}）共完成 {e2e['total']} 笔任务，"
        f"端到端成功率 {e2e['success_rate'] * 100:.1f}%"
        + ("，低于 95% 阈值" if e2e["success_rate"] < SUCCESS_THRESHOLD else "，达标")
    )

    sub_lines = [
        f"- {m['name']}: 成功率 {m['success_rate'] * 100:.1f}%, 平均时延 {m['avg_duration_ms']}ms, 样本 {m['total']}"
        for m in sub_metrics
    ]

    fail_lines = [
        f"- {f['category']}: {f['count']} 次" for f in top_fail
    ]

    summary = "\n".join(
        [
            headline,
            "",
            "## Sub Agent 明细",
            *sub_lines,
            "",
            "## Top 失败原因",
            *(fail_lines or ["- 无失败"]),
            "",
            "## 告警",
            f"- 共 {len(alerts)} 张工单（阈值 {SUCCESS_THRESHOLD * 100:.0f}%）",
        ]
    )

    return {
        "period": {"start": period_start.date().isoformat(), "end": period_end.date().isoformat()},
        "e2e": e2e,
        "top_failures": top_fail,
        "sub_agent_metrics": sub_metrics,
        "alerts": [t.__dict__ for t in alerts],
        "summary": summary,
    }


def _last_week_range() -> tuple[dt.datetime, dt.datetime]:
    today = _utc_now().date()
    last_mon = today - dt.timedelta(days=today.weekday() + 7)
    last_sun = last_mon + dt.timedelta(days=6)
    return (
        dt.datetime.combine(last_mon, dt.time.min, tzinfo=dt.timezone.utc),
        dt.datetime.combine(last_sun, dt.time.max, tzinfo=dt.timezone.utc),
    )
