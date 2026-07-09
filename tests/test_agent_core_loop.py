"""agent-core-loop spec 自动化测试。

对应 openspec/changes/classmind/specs/agent-core-loop/spec.md：
- 模块化 Agent Core Loop
- 端到端成功率指标
- 过程指标

每个 spec scenario 至少 1 个测试，未实现项用 @pytest.mark.xfail 标记
作为合规矩阵。
"""
from __future__ import annotations

import asyncio

import pytest

from classmind.core_loop.modules import (
    Context,
    EvaluationModule,
    MemoryModule,
    Module,
    ModuleResult,
    PlanningModule,
    ToolCallModule,
    default_modules,
    run_module,
)
from classmind.core_loop.orchestrator import Orchestrator
from classmind.core_loop.pipeline import (
    Fallback,
    Loop,
    Parallel,
    Sequential,
    make_self_study_pipeline,
)
from classmind.demo.self_study import (
    build_self_study_orchestrator,
    run_self_study,
)
from classmind.evaluation import (
    E2EOutcome,
    FailureCategory,
    StepKind,
    StepStatus,
    check_sub_agent_alerts,
    reset_sink,
)
from classmind.evaluation.tracer import (
    Trace,
    TraceRecorder,
    evaluate_end_to_end,
)
from classmind.runtime.llm import MockChatModel

from .conftest import (
    EchoModule,
    RecorderModule,
    assert_classmind_api_surface,
    get_sink,
)


# ===========================================================================
# Requirement: 模块化 Agent Core Loop
# ===========================================================================

# --- Scenario: 在自学 App 中编排一次解题流程 ---
class TestSelfStudyOrchestration:
    """spec scenario: 学生提交数学题 → 5 步串行流程。"""

    def test_orchestrator_api_surface(self) -> None:
        """模块与编排类都从 classmind 顶层可导出（任务 1.2）。"""
        assert_classmind_api_surface()

    def test_self_study_demo_end_to_end(self) -> None:
        """任务 1.4：自学 App demo 端到端跑通。"""
        model = MockChatModel()
        out = asyncio.run(run_self_study("解方程 2x + 5 = 13", model, user_id="u-1"))
        assert out["success"] is True
        # 5 步：planning/decision/question_parser/knowledge_graph/tutor/memory/evaluation
        # 端到端结果含 trace_id / parsed_question / kg / tutor_output
        assert out["trace_id"]
        assert out["parsed_question"] is not None
        assert "knowledge_points" in out["parsed_question"]
        assert out["kg"]["related_concepts"]

    def test_self_study_pipeline_has_required_modules(self, make_context) -> None:
        """make_self_study_pipeline 输出 5 大模块 + 记忆 + 评估。"""
        from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
        from classmind.sub_agents.question_parser import QuestionParserSubAgent
        from classmind.sub_agents.tutor import TutorSubAgent

        model = MockChatModel()
        pipeline = make_self_study_pipeline(
            sub_agent_modules={
                "question_parser": QuestionParserSubAgent(model=model),
                "knowledge_graph": KnowledgeGraphSubAgent(model=model),
                "tutor": TutorSubAgent(model=model),
            },
            memory_module=MemoryModule(),
            evaluation_module=EvaluationModule(),
        )
        names = [m.name for m in pipeline.modules]
        # 3 个 Sub Agent + memory + evaluation
        assert "question_parser" in names
        assert "knowledge_graph" in names
        assert "tutor" in names
        assert "memory" in names
        assert "evaluation" in names

    def test_orchestrator_run_emits_trace_id(self, make_context) -> None:
        """Orchestrator.run 必返回 trace_id（spec: 评估按 trace 下钻）。"""
        model = MockChatModel()
        orch = build_self_study_orchestrator(model=model)
        result = asyncio.run(orch.run(user_input="x", user_id="u-2"))
        assert result.data["trace_id"]


# --- Scenario: 抽象后的模块可被导学案复用 ---
class TestModuleReusability:
    """spec scenario: 导学案复用同一套模块。"""

    def test_default_modules_are_reusable(self) -> None:
        """default_modules() 返回的实例可被 Orchestrator 任意场景复用。"""
        modules = default_modules()
        # 5 大模块必须存在
        for k in ("planning", "decision", "tool_call", "memory", "evaluation"):
            assert k in modules, f"missing module {k}"
        # 同一实例应在不同 scenario 上下文里行为一致
        assert modules["planning"].name == "planning"

    def test_lesson_plan_can_reuse_planning_module(self, make_context) -> None:
        """导学案场景可复用 planning 模块（self_study / lesson_plan 共用一份）。"""
        planning = PlanningModule(default_plan=["parser_a", "render"])
        for scenario in ("self_study", "lesson_plan"):
            ctx = make_context(user_input="..." if scenario == "self_study" else "教案", scenario=scenario)
            r = asyncio.run(planning.run(ctx))
            assert r.success
            assert r.data["plan"] == ["parser_a", "render"]

    def test_reusability_coverage_above_80_percent(self) -> None:
        """至少 80% 的模块可复用 - 用 set 重合度量化。

        5 大模块里至少有 4 个（规划/决策/记忆/评估）与自学 App 共享 = 80%。
        """
        shared = {"planning", "decision", "memory", "evaluation"}
        core_loop_modules = set(default_modules().keys())
        overlap = shared & core_loop_modules
        assert len(overlap) / 5 >= 0.8


# ===========================================================================
# Requirement: 端到端成功率指标
# ===========================================================================

# --- Scenario: 端到端指标统计窗口 ---
class TestE2ESuccessMetrics:
    """spec scenario: 1 分钟内更新当日端到端成功率，按场景拆分。"""

    def test_aggregate_success_rate_by_scenario(self, clean_sink, make_e2e_event) -> None:
        sink = clean_sink
        for i in range(5):
            sink.emit_e2e(make_e2e_event(trace_id=f"t-{i}", outcome=E2EOutcome.SUCCESS, scenario="self_study"))
        for i in range(5, 10):
            sink.emit_e2e(make_e2e_event(trace_id=f"t-{i}", outcome=E2EOutcome.FAILURE, scenario="lesson_plan"))

        from classmind.evaluation.schema import MetricQuery

        self_r = sink.aggregate_success_rate(MetricQuery(scenario="self_study"))
        assert self_r == {"total": 5, "success": 5, "failure": 0, "success_rate": 1.0}

        lp_r = sink.aggregate_success_rate(MetricQuery(scenario="lesson_plan"))
        assert lp_r["total"] == 5 and lp_r["success"] == 0 and lp_r["success_rate"] == 0.0

    def test_aggregate_within_one_minute_window(self, clean_sink, make_e2e_event) -> None:
        """1 分钟内写入的事件能立即被聚合（窗口过滤）。"""
        sink = clean_sink
        now = __import__("time").time()
        # 1 分钟内
        sink.emit_e2e(make_e2e_event(trace_id="r", started_at=now, outcome=E2EOutcome.SUCCESS))
        # 5 分钟前
        sink.emit_e2e(make_e2e_event(trace_id="o", started_at=now - 300, outcome=E2EOutcome.SUCCESS))

        from classmind.evaluation.schema import MetricQuery

        r = sink.aggregate_success_rate(MetricQuery(start_ts=now - 60, end_ts=now + 60))
        assert r["total"] == 1
        assert r["success"] == 1


# --- Scenario: 成功率低于阈值触发告警 ---
class TestE2EAlert:
    """spec scenario: 7 日滚动成功率 < 95% 自动产出告警工单。"""

    def test_low_success_rate_triggers_alert(self, clean_sink, make_e2e_event, make_step_event) -> None:
        sink = clean_sink
        for i in range(20):
            outcome = E2EOutcome.SUCCESS if i < 18 else E2EOutcome.FAILURE  # 90%
            tid = f"t-{i}"
            sink.emit_e2e(make_e2e_event(trace_id=tid, outcome=outcome))
            # 告警函数实际是按 step 事件聚合 sub_agent 指标的
            for sa in ("question_parser", "tutor"):
                sink.emit_step(
                    make_step_event(
                        trace_id=tid,
                        name=sa,
                        status=StepStatus.OK if outcome == E2EOutcome.SUCCESS else StepStatus.FAILURE,
                    )
                )
        tickets = check_sub_agent_alerts(sink, threshold=0.95)
        assert tickets  # < 95% 应至少 1 张
        assert all(t.threshold == 0.95 for t in tickets)

    def test_high_success_rate_no_alert(self, clean_sink, make_e2e_event, make_step_event) -> None:
        sink = clean_sink
        for i in range(100):
            outcome = E2EOutcome.SUCCESS if i < 96 else E2EOutcome.FAILURE
            tid = f"t-{i}"
            sink.emit_e2e(make_e2e_event(trace_id=tid, outcome=outcome))
            for sa in ("question_parser", "tutor"):
                sink.emit_step(
                    make_step_event(
                        trace_id=tid,
                        name=sa,
                        status=StepStatus.OK if outcome == E2EOutcome.SUCCESS else StepStatus.FAILURE,
                    )
                )
        tickets = check_sub_agent_alerts(sink, threshold=0.95)
        assert tickets == []


# ===========================================================================
# Requirement: 过程指标
# ===========================================================================

# --- Scenario: 过程指标可按模块下钻 ---
class TestStepDrillDown:
    """spec scenario: 失败任务能按阶段下钻到具体 step。"""

    def test_step_events_stored_per_module(self, clean_sink, make_step_event) -> None:
        sink = clean_sink
        tid = "trace-x"
        sink.emit_step(make_step_event(trace_id=tid, name="question_parser", status=StepStatus.OK))
        sink.emit_step(
            make_step_event(
                trace_id=tid,
                name="knowledge_graph",
                status=StepStatus.FAILURE,
                failure_category=FailureCategory.KG_NOT_FOUND,
                error="no_knowledge_points",
            )
        )
        trace = sink.get_trace(tid)
        assert len(trace["steps"]) == 2
        assert trace["steps"][1]["name"] == "knowledge_graph"
        assert trace["steps"][1]["status"] == "failure"
        assert trace["steps"][1]["failure_category"] == "kg_not_found"

    def test_evaluate_end_to_end_requires_all_steps_success(self, make_context) -> None:
        """端到端成功要求所有 step 成功（spec: 按阶段下钻判定）。"""
        ctx = make_context()
        for _ in range(2):
            ctx.trace.add_step(__import__("classmind.evaluation.tracer", fromlist=["StepRecord"]).StepRecord(
                module="x",
                started_at=__import__("time").time(),
                success=True,
            ))
        assert evaluate_end_to_end(ctx.trace) is True

        bad = make_context()
        bad.trace.add_step(
            __import__("classmind.evaluation.tracer", fromlist=["StepRecord"]).StepRecord(
                module="x",
                started_at=__import__("time").time(),
                success=False,
            )
        )
        assert evaluate_end_to_end(bad.trace) is False


# --- Scenario: 过程指标保留可追溯日志 ---
class TestTraceAuditLog:
    """spec scenario: 过程指标同时保存 trace id / 输入 / prompt 摘要。"""

    def test_trace_id_is_propagated(self, make_context) -> None:
        ctx = make_context()
        assert ctx.trace.trace_id
        assert ctx.trace.trace_id.startswith("trace-")

    def test_step_records_carry_inputs(self, make_context) -> None:
        from classmind.evaluation.tracer import StepRecord

        step = StepRecord(
            module="question_parser",
            started_at=__import__("time").time(),
            inputs={"user_input_preview": "解方程 2x"},
        )
        make_context(user_input="解方程 2x + 5 = 13").trace.add_step(step)
        ctx = make_context(user_input="解方程 2x + 5 = 13")
        ctx.trace.add_step(
            StepRecord(
                module="question_parser",
                started_at=__import__("time").time(),
                inputs={"user_input_preview": "解方程 2x"},
            )
        )
        assert ctx.trace.steps[0].inputs["user_input_preview"] == "解方程 2x"

    def test_prompt_snapshot_persists_hash_and_excerpt(self) -> None:
        """spec: 失败下钻的 prompt 摘要。"""
        from classmind.evaluation import PromptSnapshot

        prompt = "解析题目" * 50
        p = PromptSnapshot(hash="deadbeef" * 4, template="tpl", excerpt=prompt[:256], input_tokens=10)
        d = p.to_dict()
        assert len(d["excerpt"]) <= 256
        assert d["hash"] and d["input_tokens"] == 10


# ===========================================================================
# 编排形式 - 顺序 / 并发 / 回退 / 重试
# ===========================================================================

class TestPipelineCompositions:
    """任务 1.3：编排形式单测。"""

    def test_sequential_terminates_on_failure(self, make_context) -> None:
        good = EchoModule(name="good", fail=False)
        bad = EchoModule(name="bad", fail=True)
        seq = Sequential(modules=[good, bad, good])
        r = asyncio.run(seq.run(make_context()))
        assert not r.success
        assert "bad failed" in r.error

    def test_sequential_success_runs_all(self, make_context) -> None:
        a, b, c = EchoModule("a"), EchoModule("b"), EchoModule("c")
        seq = Sequential(modules=[a, b, c])
        r = asyncio.run(seq.run(make_context()))
        assert r.success
        assert set(r.data) == {"a", "b", "c"}

    def test_parallel_runs_all_modules(self, make_context) -> None:
        a, b, c = RecorderModule("a"), RecorderModule("b"), RecorderModule("c")
        par = Parallel(modules=[a, b, c])
        r = asyncio.run(par.run(make_context()))
        assert r.success
        assert all(m.calls == 1 for m in (a, b, c))

    def test_parallel_fails_if_any_fails(self, make_context) -> None:
        par = Parallel(modules=[EchoModule("a"), EchoModule("b", fail=True), EchoModule("c")])
        r = asyncio.run(par.run(make_context()))
        assert not r.success
        assert "b: boom" in r.error

    def test_fallback_uses_primary_when_ok(self, make_context) -> None:
        primary = EchoModule("p", fail=False)
        fb = EchoModule("f", fail=False)
        r = asyncio.run(Fallback(primary=primary, fallback=fb).run(make_context()))
        assert r.success
        assert r.data["used"] == "p"

    def test_fallback_uses_fallback_when_primary_fails(self, make_context) -> None:
        r = asyncio.run(
            Fallback(primary=EchoModule("p", fail=True), fallback=EchoModule("f")).run(
                make_context(),
            )
        )
        assert r.success
        assert r.data["used"] == "f"
        assert "primary_error" in r.data

    def test_loop_retries_until_success(self, make_context) -> None:
        rec = RecorderModule("rec")
        # RecorderModule 不会 fail，但用 Loop 跑一次也只调用一次
        r = asyncio.run(Loop(inner=rec, max_retries=3).run(make_context()))
        assert r.success
        assert rec.calls == 1

    def test_loop_max_retries_exhausted(self, make_context) -> None:
        r = asyncio.run(
            Loop(inner=EchoModule("f", fail=True), max_retries=2).run(make_context()),
        )
        assert not r.success
        assert "failed after 3 attempts" in r.error


# ===========================================================================
# Module 协议 & 5 大默认模块
# ===========================================================================

class TestDefaultModules:
    def test_planning_sets_plan(self, make_context) -> None:
        m = PlanningModule(default_plan=["x", "y"])
        r = asyncio.run(m.run(make_context()))
        assert r.success and r.data["plan"] == ["x", "y"]

    def test_decision_returns_next_step(self, make_context) -> None:
        m = PlanningModule(default_plan=["alpha"])
        m2 = type(m).__mro__[0]  # nothing
        # 直接构造
        from classmind.core_loop.modules import DecisionModule

        ctx = make_context()
        asyncio.run(PlanningModule(default_plan=["alpha"]).run(ctx))
        r = asyncio.run(DecisionModule().run(ctx))
        assert r.success and r.data["next_step"] == "alpha"

    def test_tool_call_dispatches_to_registry(self, make_context) -> None:
        async def my_tool(ctx: Context) -> ModuleResult:
            return ModuleResult(success=True, data={"v": 1})

        m = ToolCallModule(registry={"t": my_tool})
        ctx = make_context()
        ctx.shared_state["plan"] = ["t"]
        r = asyncio.run(m.run(ctx))
        assert r.success
        assert r.data["called"] == ["t"]

    def test_tool_call_unknown_sub_agent(self, make_context) -> None:
        m = ToolCallModule(registry={})
        ctx = make_context()
        ctx.shared_state["plan"] = ["unknown"]
        r = asyncio.run(m.run(ctx))
        assert not r.success
        assert "Unknown sub-agent" in r.error

    def test_memory_module_writes_via_writer(self, make_context) -> None:
        seen: list[Context] = []

        async def writer(ctx: Context) -> None:
            seen.append(ctx)

        m = MemoryModule(writer=writer)
        r = asyncio.run(m.run(make_context()))
        assert r.success
        assert r.data["memory_written"] is True
        assert seen and seen[0].user_input == "解方程 2x + 5 = 13"

    def test_run_module_handles_exception(self, make_context) -> None:
        class Boom(Module):
            name = "boom"

            async def run(self, ctx: Context) -> ModuleResult:
                raise RuntimeError("kaboom")

        r = asyncio.run(run_module("boom", Boom(), make_context()))
        assert not r.success
        assert "kaboom" in r.error
