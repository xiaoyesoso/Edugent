"""前端契约测试 - 验证 CLI / Demo / 评估看板输出的 JSON / 文本契约。

ClassMind 暂无 Web 前端，但业务侧（自学 App、导学案）会消费：
- `examples/run_self_study_demo.py` 输出的 JSON
- `scripts/eval_self_test.py` 输出的报告
- `scripts/smoke_real_model.py` 的 stdout
- 评估周报 `generate_weekly_report` 的 summary 文本

这一组测试把上述输出的 schema 钉死，作为"前端可消费的契约"。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from classmind.evaluation import (
    InMemoryEventSink,
    generate_weekly_report,
    get_sink,
    reset_sink,
)
from classmind.evaluation.schema import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    MetricQuery,
    StepEvent,
    StepKind,
    StepStatus,
)
from classmind.evaluation.reports import AlertTicket
from classmind.runtime.llm import MockChatModel


REPO_ROOT = Path(__file__).resolve().parent.parent


# ===========================================================================
# 自学 App demo 输出契约 (examples/run_self_study_demo.py)
# ===========================================================================

class TestSelfStudyDemoContract:
    """自学 App demo 输出 JSON 必含字段 + 类型约束。"""

    def test_demo_output_schema(self) -> None:
        """跑 demo 一次，验证输出 schema 符合前端约定。"""
        import asyncio

        from classmind.demo.self_study import run_self_study

        result = asyncio.run(run_self_study("解方程 2x + 5 = 13", MockChatModel(), user_id="u-frontend"))

        # 顶层字段
        assert isinstance(result, dict)
        for key in ("success", "error", "trace_id", "parsed_question", "kg", "tutor_output", "steps"):
            assert key in result, f"demo 输出缺字段 {key}"

        assert isinstance(result["success"], bool)
        # trace_id 必为非空字符串（UUID 或 trace- 前缀都可）
        assert isinstance(result["trace_id"], str) and result["trace_id"]

        # parsed_question 必含 knowledge_points
        pq = result["parsed_question"]
        assert isinstance(pq, dict)
        assert "knowledge_points" in pq
        assert isinstance(pq["knowledge_points"], list)

        # kg 必含 related_concepts / prerequisites
        kg = result["kg"]
        assert isinstance(kg["related_concepts"], list)
        assert isinstance(kg["prerequisites"], list)

        # tutor_output 必含 pushed / explanation
        to = result["tutor_output"]
        assert isinstance(to["pushed"], list)
        assert "explanation" in to["explanation"]

        # steps 必含 module / success / latency_ms
        for s in result["steps"]:
            assert set(s.keys()) >= {"module", "success", "latency_ms", "error"}

    def test_demo_output_is_json_serializable(self) -> None:
        """前端能直接 JSON.parse 该输出（不允许 datetime / set 等不可序列化类型）。"""
        import asyncio

        from classmind.demo.self_study import run_self_study

        result = asyncio.run(run_self_study("2x + 5 = 13", MockChatModel()))
        s = json.dumps(result, ensure_ascii=False, default=str)
        # 解析回来不丢字段
        rt = json.loads(s)
        assert rt["trace_id"] == result["trace_id"]


# ===========================================================================
# 评估周报契约 (scripts/eval_self_test.py + generate_weekly_report)
# ===========================================================================

class TestWeeklyReportContract:
    """周报结构化字段 + 自然语言摘要段落。"""

    @pytest.fixture
    def seeded_sink(self) -> InMemoryEventSink:
        reset_sink()
        sink = get_sink()
        now = 1_780_800_000.0  # 固定时间，方便断言
        for i in range(10):
            sink.emit_e2e(
                E2EEvent(
                    trace_id=f"t-{i}",
                    task_id=f"task-{i}",
                    scenario="self_study",
                    user_id="u-1",
                    outcome=E2EOutcome.SUCCESS if i < 8 else E2EOutcome.FAILURE,
                    started_at=now + i,
                    ended_at=now + i + 1,
                    duration_ms=1000,
                    sub_agents_used=["question_parser", "tutor"],
                    failure_category=None if i < 8 else FailureCategory.JSON_PARSE,
                    error=None if i < 8 else "json_parse_failed: bad",
                )
            )
        return sink

    def test_report_required_keys(self, seeded_sink) -> None:
        report = generate_weekly_report(seeded_sink)
        for key in ("period", "e2e", "top_failures", "sub_agent_metrics", "alerts", "summary"):
            assert key in report, f"周报缺 {key}"

        # period 是 ISO 日期
        assert "start" in report["period"]
        assert "end" in report["period"]

    def test_report_summary_contains_required_sections(self, seeded_sink) -> None:
        report = generate_weekly_report(seeded_sink)
        summary = report["summary"]
        # 至少要含三段标题
        assert "## Sub Agent 明细" in summary
        assert "## Top 失败原因" in summary
        assert "## 告警" in summary

    def test_report_e2e_aggregates_correctly(self, seeded_sink) -> None:
        report = generate_weekly_report(seeded_sink)
        assert report["e2e"]["total"] == 10
        assert report["e2e"]["success"] == 8
        assert abs(report["e2e"]["success_rate"] - 0.8) < 1e-9

    def test_alert_ticket_json_serializable(self) -> None:
        """工单要能被前端 / IM 系统 JSON 化。"""
        t = AlertTicket(
            ticket_id="alert-x-1",
            sub_agent="tutor",
            window="7d",
            success_rate=0.5,
            threshold=0.95,
            sample_size=20,
            created_at=1_780_000_000.0,
            payload={"name": "tutor"},
        )
        d = json.loads(json.dumps(t.__dict__))
        assert d["ticket_id"] == "alert-x-1"
        assert d["sub_agent"] == "tutor"
        assert d["threshold"] == 0.95


# ===========================================================================
# 评估看板数据契约 - 业务方用 JSON 渲染
# ===========================================================================

class TestEvaluationDashboardContract:
    """评估看板的 JSON 字段：aggregate / top_failure / sub_agent。"""

    def test_dashboard_aggregate_keys(self, clean_sink) -> None:
        clean_sink.emit_e2e(
            E2EEvent(trace_id="t-1", outcome=E2EOutcome.SUCCESS, scenario="self_study"),
        )
        clean_sink.emit_e2e(
            E2EEvent(
                trace_id="t-2",
                outcome=E2EOutcome.FAILURE,
                scenario="self_study",
                failure_category=FailureCategory.LLM_ERROR,
                error="llm_call_failed: timeout",
            ),
        )
        agg = clean_sink.aggregate_success_rate(MetricQuery(scenario="self_study"))
        # 前端要的字段
        assert set(agg.keys()) >= {"total", "success", "failure", "success_rate"}

    def test_dashboard_sub_agent_metrics_keys(self, clean_sink) -> None:
        clean_sink.emit_step(
            StepEvent(
                trace_id="t-1",
                kind=StepKind.SUB_AGENT,
                name="tutor",
                status=StepStatus.OK,
                duration_ms=200,
            )
        )
        ms = clean_sink.sub_agent_metrics()
        assert ms
        for m in ms:
            for key in ("name", "total", "success", "success_rate", "avg_duration_ms"):
                assert key in m, f"看板缺 {key}"

    def test_dashboard_top_failure_keys(self, clean_sink) -> None:
        clean_sink.emit_e2e(
            E2EEvent(
                trace_id="t-1",
                outcome=E2EOutcome.FAILURE,
                failure_category=FailureCategory.JSON_PARSE,
                error="json_parse_failed: bad",
            )
        )
        top = clean_sink.top_failure_reasons(n=5)
        assert top
        for r in top:
            assert {"category", "count"} <= set(r.keys())


# ===========================================================================
# Trace 下钻契约 - 业务方用 trace_id 拉一条 trace 详情
# ===========================================================================

class TestTraceDrillDownContract:
    """get_trace(trace_id) 的返回结构。"""

    def test_get_trace_returns_e2e_and_steps(self, clean_sink) -> None:
        clean_sink.emit_e2e(E2EEvent(trace_id="abc", outcome=E2EOutcome.SUCCESS))
        clean_sink.emit_step(StepEvent(trace_id="abc", name="tutor", status=StepStatus.OK))
        clean_sink.emit_step(StepEvent(trace_id="abc", name="parser", status=StepStatus.OK))

        t = clean_sink.get_trace("abc")
        assert t["trace_id"] == "abc"
        assert len(t["e2e"]) == 1
        assert len(t["steps"]) == 2
        # steps 按 started_at 排序
        ts = [s["started_at"] for s in t["steps"]]
        assert ts == sorted(ts)

    def test_get_trace_json_serializable(self, clean_sink) -> None:
        clean_sink.emit_step(StepEvent(trace_id="abc", name="x"))
        t = clean_sink.get_trace("abc")
        s = json.dumps(t, ensure_ascii=False, default=str)
        assert "trace_id" in s


# ===========================================================================
# Demo / 脚本冒烟契约 - 跑通入口脚本并断言 stdout 关键字段
# ===========================================================================

class TestScriptsSmoke:
    """examples/run_self_study_demo.py 的 stdout 必须含 trace_id + parsed_question。"""

    def test_self_study_demo_prints_json(self) -> None:
        env = os.environ.copy()
        env.setdefault("PYTHONPATH", str(REPO_ROOT / "src"))
        # 强制 mock 后端
        proc = subprocess.run(
            [sys.executable, "-m", "examples.run_self_study_demo",
             "--backend", "mock", "--question", "解方程 2x + 5 = 13"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        out = proc.stdout
        # 关键字段都在 stdout 里
        assert "trace_id" in out
        assert "parsed_question" in out
        assert "knowledge_points" in out
        assert "kg" in out
        assert "tutor_output" in out
        # 应是合法 JSON
        json_start = out.find("{")
        assert json_start > 0
        body = out[json_start:]
        parsed = json.loads(body)
        assert parsed["success"] is True
