"""评估模块 - 事件 sink（任务 2.1）。

内存版 EventSink：先支持阶段二回归测试，后续可换 SQLite/ClickHouse。

接口：
- emit_e2e(event)         - 写入端到端事件
- emit_step(event)        - 写入单步事件
- query_e2e(q)            - 过滤 e2e 事件
- query_steps(q)          - 过滤 step 事件
- aggregate_success_rate(q) - 成功率
- top_failure_reasons(q, n) - Top N 失败原因
- sub_agent_metrics(q)    - Sub Agent 成功率 / 时延
- get_trace(trace_id)     - 完整 trace + prompt 摘要
"""
from __future__ import annotations

import collections
import time
from typing import Iterable

from classmind.evaluation.schema import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    MetricQuery,
    StepEvent,
    StepStatus,
)


class InMemoryEventSink:
    """线程不安全的内存 sink - 单元测试与阶段二本地开发用。"""

    def __init__(self) -> None:
        self.e2e: list[E2EEvent] = []
        self.steps: list[StepEvent] = []

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------
    def emit_e2e(self, event: E2EEvent) -> None:
        self.e2e.append(event)

    def emit_step(self, event: StepEvent) -> None:
        self.steps.append(event)

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def _match_window(self, ts: float, q: MetricQuery) -> bool:
        if q.start_ts is not None and ts < q.start_ts:
            return False
        if q.end_ts is not None and ts > q.end_ts:
            return False
        return True

    def query_e2e(self, q: MetricQuery | None = None) -> list[E2EEvent]:
        q = q or MetricQuery()
        return [
            e
            for e in self.e2e
            if (q.scenario is None or e.scenario == q.scenario)
            and self._match_window(e.started_at, q)
        ]

    def query_steps(self, q: MetricQuery | None = None) -> list[StepEvent]:
        q = q or MetricQuery()
        return [
            s
            for s in self.steps
            if self._match_window(s.started_at, q)
        ]

    # ------------------------------------------------------------------
    # 聚合
    # ------------------------------------------------------------------
    def aggregate_success_rate(self, q: MetricQuery | None = None) -> dict:
        """返回 {total, success, failure, success_rate}。"""
        events = self.query_e2e(q)
        if not events:
            return {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0}
        succ = sum(1 for e in events if e.outcome == E2EOutcome.SUCCESS)
        fail = sum(1 for e in events if e.outcome != E2EOutcome.SUCCESS)
        return {
            "total": len(events),
            "success": succ,
            "failure": fail,
            "success_rate": succ / len(events) if events else 0.0,
        }

    def top_failure_reasons(
        self,
        q: MetricQuery | None = None,
        n: int = 5,
    ) -> list[dict]:
        events = [e for e in self.query_e2e(q) if e.outcome != E2EOutcome.SUCCESS]
        counter: collections.Counter[str] = collections.Counter()
        for e in events:
            cat = e.failure_category.value if e.failure_category else "unknown"
            counter[cat] += 1
        return [
            {"category": cat, "count": cnt}
            for cat, cnt in counter.most_common(n)
        ]

    def sub_agent_metrics(self, q: MetricQuery | None = None) -> list[dict]:
        """按 sub_agent.name 聚合：成功率 + 平均时延。"""
        steps = self.query_steps(q)
        buckets: dict[str, list[StepEvent]] = collections.defaultdict(list)
        for s in steps:
            if s.kind.value == "sub_agent":
                buckets[s.name].append(s)

        out = []
        for name, items in buckets.items():
            succ = sum(1 for s in items if s.status == StepStatus.OK)
            total = len(items)
            avg_ms = (
                sum(s.duration_ms for s in items) / total if total else 0
            )
            out.append(
                {
                    "name": name,
                    "total": total,
                    "success": succ,
                    "success_rate": succ / total if total else 0.0,
                    "avg_duration_ms": round(avg_ms, 1),
                }
            )
        out.sort(key=lambda x: x["name"])
        return out

    def get_trace(self, trace_id: str) -> dict:
        e2e = [e for e in self.e2e if e.trace_id == trace_id]
        steps = sorted(
            (s for s in self.steps if s.trace_id == trace_id),
            key=lambda s: s.started_at,
        )
        return {
            "trace_id": trace_id,
            "e2e": [e.to_dict() for e in e2e],
            "steps": [s.to_dict() for s in steps],
        }


# ---------------------------------------------------------------------------
# 全局默认 sink（生产可换 DB 实现）
# ---------------------------------------------------------------------------
_singleton: InMemoryEventSink | None = None


def get_sink() -> InMemoryEventSink:
    global _singleton
    if _singleton is None:
        _singleton = InMemoryEventSink()
    return _singleton


def reset_sink() -> None:
    """测试辅助：清空全局 sink。"""
    global _singleton
    _singleton = InMemoryEventSink()


# ---------------------------------------------------------------------------
# 分类辅助
# ---------------------------------------------------------------------------
_FAILURE_MAP: dict[str, FailureCategory] = {
    "llm_call_failed": FailureCategory.LLM_ERROR,
    "json_parse_failed": FailureCategory.JSON_PARSE,
    "timeout": FailureCategory.TIMEOUT,
    "no_knowledge_points": FailureCategory.KG_NOT_FOUND,
    "validation": FailureCategory.VALIDATION,
}


def classify_error(message: str | None) -> FailureCategory:
    """按错误关键字映射失败分类。"""
    if not message:
        return FailureCategory.UNKNOWN
    for key, cat in _FAILURE_MAP.items():
        if key in message:
            return cat
    return FailureCategory.UNKNOWN


def now_ts() -> float:
    return time.time()
