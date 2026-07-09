"""端到端冒烟 - 业务侧 demo 入口（examples / scripts）跑通并断言关键输出。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_module(module: str, *args: str, env_extra: dict[str, str] | None = None, clear_real_llm_env: bool = True) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    env.setdefault("PYTHONUNBUFFERED", "1")
    if clear_real_llm_env:
        # 默认清掉：业务 demo 测试不应该触发真模型
        for k in ("DASHSCOPE_API_KEY", "QWEN_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST", "OLLAMA_MODEL"):
            env.pop(k, None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestSelfStudyDemoEndToEnd:
    def test_demo_uses_mock_backend(self) -> None:
        proc = _run_module("examples.run_self_study_demo", "--backend", "mock")
        assert proc.returncode == 0, proc.stderr
        out = proc.stdout
        assert "backend=mock-llm" in out
        # 末尾的 JSON 块必含 success / trace_id
        body = out[out.find("{") :]
        j = json.loads(body)
        assert j["success"] is True
        assert j["trace_id"]

    def test_demo_with_custom_question(self) -> None:
        proc = _run_module(
            "examples.run_self_study_demo",
            "--backend", "mock",
            "--question", "3(x-1) = 6",
            "--user-id", "u-42",
        )
        assert proc.returncode == 0, proc.stderr
        # demo 会在 stdout 头部打印 question 参数，trace_id 必出现
        assert "3(x-1) = 6" in proc.stdout
        assert "trace_id" in proc.stdout


class TestEvalSelfTestEndToEnd:
    def test_eval_self_test_prints_report(self) -> None:
        proc = _run_module("scripts.eval_self_test")
        # 这个脚本没有 SystemExit，按理返回 0；如果有错会非 0
        assert proc.returncode == 0, proc.stderr
        out = proc.stdout
        # 各段标题都要有
        assert "aggregate_success_rate" in out
        assert "top_failure_reasons" in out
        assert "sub_agent_metrics" in out
        assert "check_sub_agent_alerts" in out
        assert "generate_weekly_report" in out


class TestSmokeRealModel:
    """scripts/smoke_real_model.py：需要真实 API Key 才跑得动。"""

    def test_smoke_real_model_runs(self) -> None:
        if not (os.environ.get("DASHSCOPE_API_KEY") or os.environ.get("QWEN_API_KEY")):
            pytest.skip("未配置 DASHSCOPE/QWEN API Key，跳过真模型冒烟")
        # 真模型冒烟必须保留环境变量（不 clear）
        proc = _run_module("scripts.smoke_real_model", clear_real_llm_env=False)
        assert proc.returncode == 0, proc.stderr
        out = proc.stdout
        # 真模型输出三个 Sub Agent 的 success=True
        for name in ("question_parser", "knowledge_graph", "tutor"):
            assert f"[{name}]" in out
            assert "success=True" in out


class TestPytestInfrastructure:
    def test_pytest_collects_all_files(self) -> None:
        """确保所有 spec 都被覆盖。"""
        # 简单 sanity：跑自身，期望无错误
        proc = _run_module("pytest", "--collect-only", "-q")
        assert proc.returncode == 0, proc.stderr
        # 必须收集到 5 个核心 spec 文件
        for f in (
            "test_agent_core_loop.py",
            "test_agent_runtime.py",
            "test_sub_agents_tools.py",
            "test_working_context_memory.py",
            "test_evaluation.py",
            "test_frontend_contracts.py",
            "test_demos_e2e.py",
        ):
            assert f in proc.stdout
