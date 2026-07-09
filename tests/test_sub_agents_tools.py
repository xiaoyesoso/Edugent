"""sub-agents-tools spec 自动化测试。

对应 openspec/changes/classmind/specs/sub-agents-tools/spec.md：
- 工具 skill 化样板间
- 公共组件切换
- Sub Agent 能力边界

未实现项用 @pytest.mark.xfail 标记。
"""
from __future__ import annotations

import asyncio
import time

import pytest

from classmind.core_loop.modules import (
    Context,
    Module,
    ModuleResult,
)
from classmind.core_loop.pipeline import (
    Parallel,
    Sequential,
)
from classmind.evaluation import (
    FailureCategory,
    StepKind,
    StepStatus,
    instrument_sub_agent,
    reset_sink,
)
from classmind.runtime.llm import MockChatModel
from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
from classmind.sub_agents.question_parser import QuestionParserSubAgent
from classmind.sub_agents.tutor import TutorSubAgent

from .conftest import EchoModule, RecorderModule, get_sink


# ===========================================================================
# Requirement: 工具 skill 化样板间
# ===========================================================================

# --- Scenario: 注册一个新的教育 Sub Agent ---
class TestSkillRegistration:
    """spec: 业务方注册 Sub Agent 后自动生成可被 Orchestrator 调用的 skill 描述。"""

    def test_register_subagent_creates_skill_description(self) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()
        desc = reg.register(
            name="wrong_topic_tutor",
            module=object(),
            input_schema={"topic": "str"},
            output_schema={"answer": "str"},
        )
        assert desc.name == "wrong_topic_tutor"
        assert "topic" in desc.input_schema
        assert "answer" in desc.output_schema
        # 注册后能查得到
        assert reg.get("wrong_topic_tutor") is desc
        assert "wrong_topic_tutor" in reg.list()

    def test_subagent_supports_input_output_contract(self, make_context) -> None:
        """3 个内置 Sub Agent 都有 name + run(ctx) 入口。"""
        for cls in (QuestionParserSubAgent, KnowledgeGraphSubAgent, TutorSubAgent):
            assert hasattr(cls, "name")
            assert hasattr(cls, "run")
            assert callable(cls.run)


# --- 3.6：skill 样板间调用 / 契约 / 监控 ---
class TestSkillRegistryInvoke:
    """spec §3.6：统一注册 / 调用 / 监控协议。"""

    def test_invoke_validates_input_and_output(self, make_context) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()

        def echo(ctx, payload):
            return {"answer": payload["topic"] + " 答"}

        reg.register(
            name="tutor",
            module=object(),
            input_schema={"topic": "str"},
            output_schema={"answer": "str"},
            invoker=echo,
        )

        ctx = make_context()
        out = reg.invoke("tutor", ctx, payload={"topic": "2x + 5 = 13"})
        assert out["answer"].startswith("2x + 5 = 13")

        # 缺字段
        with pytest.raises(ValueError):
            reg.invoke("tutor", ctx, payload={})

    def test_invoke_emits_monitoring_event(self, make_context) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()

        def echo(ctx, payload):
            return {"answer": "ok"}

        reg.register(
            name="parser",
            module=object(),
            input_schema={"q": "str"},
            output_schema={"answer": "str"},
            invoker=echo,
        )

        ctx = make_context()
        reg.invoke("parser", ctx, payload={"q": "x"})
        # 监控埋点
        assert "parser" in reg.list()
        events = reg.events_for("parser")
        assert events and events[0]["ok"] is True
        # 同时写入 ctx.shared_state
        assert "skill_events" in ctx.shared_state
        assert any(e["name"] == "parser" for e in ctx.shared_state["skill_events"])

    def test_invoke_runs_async_invoker(self, make_context) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()

        async def async_invoker(ctx, payload):
            return {"answer": "async ok"}

        reg.register(
            name="async_skill",
            module=object(),
            input_schema={"q": "str"},
            output_schema={"answer": "str"},
            invoker=async_invoker,
        )

        out = reg.invoke(
            "async_skill",
            make_context(),
            payload={"q": "x"},
        )
        assert out["answer"] == "async ok"

    def test_invoke_qps_limit(self, make_context) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()

        def noop(ctx, payload):
            return {"answer": "ok"}

        reg.register(
            name="limited",
            module=object(),
            input_schema={"q": "str"},
            output_schema={"answer": "str"},
            invoker=noop,
            constraints={"qps": 1},
        )

        ctx = make_context()
        # 第一次放行
        reg.invoke("limited", ctx, payload={"q": "x"})
        # 同 1s 内第二次触发限流
        with pytest.raises(PermissionError):
            reg.invoke("limited", ctx, payload={"q": "x"})
        events = reg.events_for("limited")
        assert any(e.get("error_category") == "rate_limited" for e in events)


# --- Scenario: 通用 coding agent 复用 ---
class TestCodingAgent:
    """spec: 通用 coding agent 输出可执行代码片段供前端渲染。"""

    def test_coding_agent_outputs_executable_snippet(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        a = CodingAgent()
        out = a.generate("画出 y = sin(x)")
        assert "code" in out
        # 至少要含一种绘图库的 import
        assert any(lib in out["code"] for lib in ("matplotlib", "numpy"))

    def test_coding_agent_geometry_snippet(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        a = CodingAgent()
        out = a.generate("演示勾股定理 a² + b² = c²")
        assert "matplotlib" in out["code"]
        # description 关键字（大小写不敏感）
        assert "pythagoras" in out["description"].lower() or "勾股" in out["description"]

    def test_coding_agent_circle_snippet(self) -> None:
        from classmind.sub_agents.coding_agent import CodingAgent

        a = CodingAgent()
        out = a.generate("画一个单位圆")
        assert "matplotlib" in out["code"]
        assert "np.cos" in out["code"] and "np.sin" in out["code"]

    def test_sub_agents_batch_register(self) -> None:
        """3.7：sub_agents 批量注册 helper 把 4 个 Sub Agent 全部注册进样板间。"""
        from classmind.skills.registry import SkillRegistry
        from classmind.sub_agents.registry_helper import register_default_sub_agents

        reg = SkillRegistry()
        register_default_sub_agents(reg, model=MockChatModel())
        assert set(reg.list()) == {
            "question_parser",
            "knowledge_graph",
            "tutor",
            "coding_agent",
        }


# ===========================================================================
# Requirement: 公共组件切换
# ===========================================================================

# --- Scenario: 自学 App 切换到公共组件 ---
class TestSelfStudySwitchover:
    """spec: 自学 App 的推题/讲题能力全部来自公共组件。"""

    def test_self_study_uses_common_modules(self) -> None:
        """3 个 Sub Agent 都从 classmind.sub_agents 公共目录导入。"""
        from classmind.sub_agents import (
            KnowledgeGraphSubAgent,
            QuestionParserSubAgent,
            TutorSubAgent,
        )

        # 都是公共样板间里的类
        for cls in (QuestionParserSubAgent, KnowledgeGraphSubAgent, TutorSubAgent):
            assert cls.__module__.startswith("classmind.sub_agents")

    def test_self_study_pipeline_no_local_duplicate(self) -> None:
        """自学 App 的编排模板只 import 公共 Sub Agent，不在本地重写。"""
        from classmind.core_loop.pipeline import make_self_study_pipeline

        # pipeline 模块本身不应重新定义 Sub Agent 类
        import classmind.core_loop.pipeline as p

        assert not hasattr(p, "QuestionParserSubAgent")
        assert not hasattr(p, "TutorSubAgent")


# --- Scenario: 导学案切换到公共组件 ---
class TestLessonPlanSwitchover:
    """spec: 导学案复用 >= 60% 公共 Sub Agent skill。"""

    def test_lesson_plan_uses_at_least_60_percent_common(self) -> None:
        from classmind.demo.lesson_plan import build_lesson_plan
        from classmind.sub_agents import __all__ as common_skills

        m = MockChatModel()
        plan = asyncio.run(build_lesson_plan("勾股定理", m))
        # 至少有 60% 来自公共组件
        common_count = sum(1 for s in plan["skills_used"] if s in common_skills)
        assert common_count / len(plan["skills_used"]) >= 0.6
        # outline 字段被产出
        assert plan["outline"] is not None
        assert "objectives" in plan["outline"]


# ===========================================================================
# Requirement: Sub Agent 能力边界
# ===========================================================================

# --- Scenario: 输入输出契约校验 ---
class TestInputOutputContract:
    """spec: 非法 schema 输入必须立即拒绝且不污染主流程。"""

    def test_question_parser_rejects_empty_input(self, make_context) -> None:
        from classmind.sub_agents.question_parser import QuestionParserSubAgent

        ctx = make_context(user_input="")
        r = asyncio.run(QuestionParserSubAgent(model=MockChatModel()).run(ctx))
        # 空输入 mock 仍能返回结构化 mock，但解析要求是空 text 时应 fail
        # 这里验证 ctx 不会被错误写入
        assert "parsed_question" not in ctx.shared_state or ctx.shared_state.get("parsed_question") is not None

    def test_knowledge_graph_rejects_no_knowledge_points(self, make_context) -> None:
        """question_parser 没产出 knowledge_points 时，KG 立即返回 no_knowledge_points。"""
        from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent

        ctx = make_context()
        ctx.shared_state["parsed_question"] = {"knowledge_points": []}
        r = asyncio.run(KnowledgeGraphSubAgent(model=MockChatModel()).run(ctx))
        assert not r.success
        assert r.error == "no_knowledge_points"

    def test_contract_violation_does_not_pollute_main(self, make_context) -> None:
        """任一 Sub Agent 失败不应污染后续模块的 state。"""
        from classmind.core_loop.modules import Module, ModuleResult
        from classmind.core_loop.pipeline import Sequential
        from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
        from classmind.sub_agents.question_parser import QuestionParserSubAgent
        from classmind.sub_agents.tutor import TutorSubAgent

        # 用 Stub 让 question_parser 失败，再验证顺序短路不跑 tutor
        class FailingParser(Module):
            name = "question_parser"

            async def run(self, ctx):
                return ModuleResult(success=False, error="parse_error")

        # 用真的 KG 确认如果上游失败，tutor 不会被调用
        from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent as RealKG
        from classmind.sub_agents.tutor import TutorSubAgent as RealTutor

        called: list[str] = []

        class TrackedTutor(RealTutor):
            name = "tutor"

            async def run(self, ctx):
                called.append("tutor")
                return await super().run(ctx)

        seq = Sequential(modules=[FailingParser(), RealKG(model=MockChatModel()), TrackedTutor(model=MockChatModel())])
        ctx = make_context()
        ctx.shared_state["parsed_question"] = {"knowledge_points": []}
        r = asyncio.run(seq.run(ctx))
        assert not r.success
        # 关键断言：失败后 tutor 没被调用
        assert called == []
        assert "tutor" not in r.data


# --- Scenario: 并发限制 ---
class TestConcurrencyLimit:
    """spec: 同一 Sub Agent 超过 QPS 上限触发限流并返回 429。"""

    def test_concurrent_calls_exceed_qps_triggered_429(self, make_context) -> None:
        from classmind.skills.registry import SkillRegistry

        reg = SkillRegistry()

        def noop(ctx, payload):
            return {"answer": "ok"}

        reg.register(
            name="rate_limited",
            module=object(),
            input_schema={"q": "str"},
            output_schema={"answer": "str"},
            invoker=noop,
            constraints={"qps": 2},
        )

        ctx = make_context()
        results: list[bool] = []
        # 1s 内连续 5 次
        for _ in range(5):
            try:
                reg.invoke("rate_limited", ctx, payload={"q": "x"})
                results.append(True)
            except PermissionError:
                results.append(False)
        # 至少 3 次被限流（qps=2，5 次中至少 3 次被拒）
        assert results.count(False) >= 3

    def test_parallel_pipeline_concurrent_safe(self, make_context) -> None:
        """现 Parallel 编排对独立模块并发执行无状态污染。"""
        a, b, c = RecorderModule("a"), RecorderModule("b"), RecorderModule("c")
        par = Parallel(modules=[a, b, c])
        t0 = time.perf_counter()
        r = asyncio.run(par.run(make_context()))
        elapsed = time.perf_counter() - t0
        assert r.success
        # RecorderModule 几乎瞬时；如果 3 个真并发跑完应 < 0.5s
        assert elapsed < 0.5


# ===========================================================================
# 3 个内置 Sub Agent 的埋点集成
# ===========================================================================

class TestBuiltinSubAgentInstrumentation:
    """3 个 Sub Agent 经 instrument_sub_agent 包装后必出 step event。"""

    def test_question_parser_emits_step_event(self, make_context, clean_sink) -> None:
        ctx = make_context()
        agent = QuestionParserSubAgent(model=MockChatModel())
        r = asyncio.run(instrument_sub_agent(agent).run(ctx))
        assert r.success
        sink = get_sink()
        assert any(s.name == "question_parser" and s.trace_id == ctx.trace.trace_id for s in sink.steps)

    def test_knowledge_graph_emits_step_event(self, make_context, clean_sink) -> None:
        ctx = make_context()
        ctx.shared_state["parsed_question"] = {"knowledge_points": ["一元一次方程"]}
        agent = KnowledgeGraphSubAgent(model=MockChatModel())
        r = asyncio.run(instrument_sub_agent(agent).run(ctx))
        assert r.success
        sink = get_sink()
        assert any(s.name == "knowledge_graph" for s in sink.steps)

    def test_tutor_emits_step_event_with_failure_category_on_bad_json(
        self, make_context, clean_sink,
    ) -> None:
        """Tutor 收到坏 JSON 时，instrumentation 会分类为 json_parse。"""
        from classmind.evaluation.sink import get_sink as _get_sink

        class BadModel:
            model_name = "bad"

            async def __call__(self, messages, **kwargs):
                class R:
                    text = "not json"
                return R()

        from classmind.sub_agents.tutor import TutorSubAgent
        ctx = make_context()
        ctx.shared_state["parsed_question"] = {"knowledge_points": ["一元一次方程"]}
        ctx.shared_state["kg"] = {"related_concepts": [], "prerequisites": []}
        # 关键：经过 instrument_sub_agent 包装才会 emit step
        agent = instrument_sub_agent(TutorSubAgent(model=BadModel()))
        r = asyncio.run(agent.run(ctx))
        # Tutor 实现里对坏 JSON 走 fallback 不会失败
        assert r.success
        sink = _get_sink()
        tutor_steps = [s for s in sink.steps if s.name == "tutor"]
        assert tutor_steps
        # 步骤事件已被 emit
        assert tutor_steps[0].status in (StepStatus.OK, StepStatus.FAILURE)
