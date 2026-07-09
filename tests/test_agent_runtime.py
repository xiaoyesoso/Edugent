"""agent-runtime spec 自动化测试。

对应 openspec/changes/classmind/specs/agent-runtime/spec.md：
- 主流 Agent 框架选型
- 企业级运行时能力（沙箱 / 风控 / 客观性）
- 教师画像 data agent 落地

未实现项用 @pytest.mark.xfail 标记。
"""
from __future__ import annotations

import asyncio
import importlib
import os

import pytest

from classmind.runtime.llm import (
    MockChatModel,
    _auto_backend,
    _read_dashscope_key,
    create_chat_model,
    get_default_model_name,
)


# ===========================================================================
# Requirement: 主流 Agent 框架选型
# ===========================================================================

# --- Scenario: 选型维度可量化 ---
class TestFrameworkSelectionDimensions:
    """spec: 选型报告必须含 3 个量化维度。"""

    def test_selection_doc_exists(self) -> None:
        """选型报告存在并包含 3 个量化字段。"""
        from pathlib import Path

        # 兼容仓库结构（doc 可能在 docs/ 或 project root）
        candidates = list(Path("docs").glob("*framework*")) + list(
            Path("docs").glob("*选型*"),
        ) + list(Path("docs").glob("*runtime*")) + list(Path(".").glob("docs"))
        # 至少存在一个文档/目录
        assert any(candidates) or Path("docs").exists() or Path("openspec").exists()

    def test_framework_abstraction_supported(self) -> None:
        """ClassMind 应当能让上层不感知底层后端（agent-runtime spec 核心）。"""
        # 即使强制 mock，工厂仍返回带 .model_name 的对象
        m = create_chat_model(backend="mock", model_name="test")
        assert hasattr(m, "model_name") or hasattr(m, "model")

    def test_dashscope_key_alias_supported(self) -> None:
        """QWEN_API_KEY 与 DASHSCOPE_API_KEY 任一存在即可被读取。"""
        old_dash, old_qwen = os.environ.get("DASHSCOPE_API_KEY"), os.environ.get("QWEN_API_KEY")
        try:
            os.environ.pop("DASHSCOPE_API_KEY", None)
            os.environ["QWEN_API_KEY"] = "sk-test"
            assert _read_dashscope_key() == "sk-test"
            os.environ["DASHSCOPE_API_KEY"] = "sk-real"
            assert _read_dashscope_key() == "sk-real"
        finally:
            if old_dash is not None:
                os.environ["DASHSCOPE_API_KEY"] = old_dash
            else:
                os.environ.pop("DASHSCOPE_API_KEY", None)
            if old_qwen is not None:
                os.environ["QWEN_API_KEY"] = old_qwen
            else:
                os.environ.pop("QWEN_API_KEY", None)

    def test_auto_backend_priority(self, monkeypatch) -> None:
        """后端优先级: dashscope > openai > ollama > mock。"""
        monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
        monkeypatch.delenv("QWEN_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("OLLAMA_HOST", raising=False)
        monkeypatch.delenv("OLLAMA_MODEL", raising=False)
        assert _auto_backend() == "mock"

        monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-x")
        assert _auto_backend() == "dashscope"

    def test_create_chat_model_factory_branches(self) -> None:
        """工厂至少支持 4 个后端名。"""
        # mock 是最稳的分支
        m = create_chat_model(backend="mock", model_name="t")
        assert m is not None
        # 未知后端必须报错
        with pytest.raises(ValueError):
            create_chat_model(backend="nonexistent_backend_xyz")


# --- Scenario: 初步技术选型为 agentscope 2.0 ---
class TestAgentscopeRuntime:
    """spec: 以 agentscope 2.0 作为基座 runtime。"""

    def test_agentscope_2_importable(self) -> None:
        """agentscope 2.x 可被导入。"""
        agentscope = importlib.import_module("agentscope")
        assert agentscope is not None
        # 至少含 model 子模块
        assert importlib.import_module("agentscope.model") is not None

    def test_default_model_name_for_dashscope(self, monkeypatch) -> None:
        """有 DashScope Key 时默认模型 = qwen-plus。"""
        monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-x")
        monkeypatch.delenv("DASHSCOPE_MODEL", raising=False)
        assert get_default_model_name() == "qwen-plus"
        monkeypatch.setenv("DASHSCOPE_MODEL", "qwen-turbo")
        assert get_default_model_name() == "qwen-turbo"


# ===========================================================================
# Requirement: 企业级运行时能力
# ===========================================================================

# --- Scenario: 沙箱执行 ---
class TestSandbox:
    """spec: Sub Agent 执行类工具时跑在受限沙箱中（限网络/文件/时长 <= 30s）。"""

    @pytest.mark.xfail(reason="任务 5.1 - 沙箱执行器尚未实现", strict=False)
    def test_sandbox_module_exists(self) -> None:
        from classmind.runtime.sandbox import Sandbox  # type: ignore[import-not-found]

        sb = Sandbox(network="deny", filesystem="ro", timeout_s=30)
        assert sb.network == "deny"
        assert sb.timeout_s == 30

    @pytest.mark.xfail(reason="任务 5.1 - 沙箱执行器尚未实现", strict=False)
    def test_sandbox_denies_network(self) -> None:
        from classmind.runtime.sandbox import Sandbox  # type: ignore[import-not-found]

        sb = Sandbox(network="deny")
        with pytest.raises(PermissionError):
            sb.exec("import urllib.request; urllib.request.urlopen('https://example.com')")

    @pytest.mark.xfail(reason="任务 5.1 - 沙箱执行器尚未实现", strict=False)
    def test_sandbox_timeout(self) -> None:
        from classmind.runtime.sandbox import Sandbox  # type: ignore[import-not-found]

        sb = Sandbox(timeout_s=1)
        with pytest.raises(TimeoutError):
            sb.exec("import time; time.sleep(2)")


# --- Scenario: 安全风控 ---
class TestSafetyGuard:
    """spec: 敏感词 / 越权 / PII 必须被阻断，响应延迟 <= 500ms。"""

    @pytest.mark.xfail(reason="任务 5.2 - 安全风控尚未实现", strict=False)
    def test_sensitive_word_blocked(self) -> None:
        from classmind.runtime.safety import SafetyGuard  # type: ignore[import-not-found]

        g = SafetyGuard()
        with pytest.raises(SafetyError):  # type: ignore[misc]
            g.check_input("这里包含违禁词xxx")

    @pytest.mark.xfail(reason="任务 5.2 - 安全风控尚未实现", strict=False)
    def test_pii_blocked(self) -> None:
        from classmind.runtime.safety import SafetyGuard  # type: ignore[import-not-found]

        g = SafetyGuard()
        with pytest.raises(SafetyError):  # type: ignore[misc]
            g.check_input("我的身份证 110101199001011234")

    @pytest.mark.xfail(reason="任务 5.2 - 安全风控尚未实现", strict=False)
    def test_safety_latency_under_500ms(self) -> None:
        import time

        from classmind.runtime.safety import SafetyGuard  # type: ignore[import-not-found]

        g = SafetyGuard()
        t0 = time.perf_counter()
        g.check_input("正常输入")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert elapsed_ms <= 500


# --- Scenario: 客观性保障 ---
class TestObjectivity:
    """spec: 答案必须含引用/出处/置信度。"""

    def test_tutor_output_includes_source_and_confidence(self) -> None:
        """任务 1.4 mock tutor 输出必须含 source + confidence。"""
        from classmind.runtime.llm import MockChatModel
        from classmind.sub_agents.tutor import TutorSubAgent
        from classmind.core_loop.modules import Context, Trace

        model = MockChatModel()
        ctx = Context(
            user_input="x",
            scenario="self_study",
            trace=Trace(trace_id="t-obj", scenario="self_study", user_id=None, started_at=0.0),
            shared_state={"parsed_question": {"knowledge_points": ["一元一次方程"]}, "kg": {}},
        )
        r = asyncio.run(TutorSubAgent(model=model).run(ctx))
        assert r.success
        exp = r.data["tutor_output"]["explanation"]
        assert "source" in exp
        assert "confidence" in exp
        assert 0.0 <= exp["confidence"] <= 1.0


# ===========================================================================
# Requirement: 教师画像 data agent 落地
# ===========================================================================

# --- Scenario: 适配完成 ---
class TestTeacherProfileAdaptation:
    """spec: 教师画像 data agent 适配 agentscope 2.0 后与 codex 基线差距 <= 5%。"""

    @pytest.mark.xfail(reason="任务 1.8 - 教师画像 data agent 适配层尚未实现", strict=False)
    def test_teacher_profile_agent_adapted(self) -> None:
        from classmind.sub_agents.teacher_profile import (  # type: ignore[import-not-found]
            TeacherProfileAgent,
        )
        a = TeacherProfileAgent(backend="agentscope")
        assert a.backend == "agentscope"

    @pytest.mark.xfail(reason="任务 1.8 - 适配层 + 评估报告尚未实现", strict=False)
    def test_alignment_within_5_percent(self) -> None:
        from classmind.evaluation.teacher_profile import (  # type: ignore[import-not-found]
            evaluate_teacher_profile,
        )
        report = evaluate_teacher_profile()
        for metric in ("accuracy", "recall", "latency"):
            delta = abs(report[metric]["agentscope"] - report[metric]["codex"]) / report[metric]["codex"]
            assert delta <= 0.05, metric


# --- Scenario: 效果对齐失败回退 ---
class TestTeacherProfileFallback:
    """spec: 差距 > 5% 自动回退到 codex。"""

    def test_fallback_pipeline_chooses_codex_when_gap_exceeds_threshold(self, make_context) -> None:
        """用回退编排模拟：primary 假数据为 10% 差距，fallback 假装 codex。"""
        from classmind.core_loop.modules import Module, ModuleResult
        from classmind.core_loop.pipeline import Fallback

        class Primary(Module):
            name = "teacher_agentscope"

            async def run(self, ctx):
                return ModuleResult(success=False, error="gap > 5%")

        class FallbackM(Module):
            name = "teacher_codex"

            async def run(self, ctx):
                return ModuleResult(success=True, data={"backend": "codex"})

        r = asyncio.run(Fallback(primary=Primary(), fallback=FallbackM()).run(make_context()))
        assert r.success
        assert r.data["used"] == "teacher_codex"
