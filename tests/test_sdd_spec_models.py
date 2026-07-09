"""SDD Spec 模型单元测试（PRD §9.3）。

覆盖：
- AgentSpec / ToolSpec / OrchestratorSpec 的 model_validate 成功
- 缺必填字段时抛 ValidationError
- agent_id / tool_id / scenario_id 的 URI 格式校验
- generate CLI 的渲染与写入
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from classmind.sdd.generate import generate
from classmind.sdd.spec_models import AgentSpec, OrchestratorSpec, ToolSpec


# ===========================================================================
# AgentSpec
# ===========================================================================

def _valid_agent_data() -> dict:
    return {
        "agent_id": "agent://edu/push-question",
        "version": "v1.0.0",
        "scenario": "self_study",
        "description": "基于学生知识点推荐练习题",
        "input_schema": {"user_id": "str", "knowledge_point_id": "str"},
        "output_schema": {"questions": "list"},
        "trigger_condition": "学生完成章节学习后",
        "execution_steps": ["查询知识点", "检索题目", "排序推荐"],
        "success_criteria": "推荐题目与知识点一致率 >= 98%",
        "failure_handling": "重试 3 次后降级为热门题目",
        "safety_constraints": "题目内容需通过适龄性审核",
        "performance_constraints": "响应时间 < 2s，Token < 4096",
    }


class TestAgentSpec:
    def test_model_validate_success(self) -> None:
        spec = AgentSpec.model_validate(_valid_agent_data())
        assert spec.agent_id == "agent://edu/push-question"
        assert spec.version == "v1.0.0"
        assert spec.scenario == "self_study"
        assert len(spec.execution_steps) == 3

    @pytest.mark.parametrize("missing", [
        "agent_id", "version", "scenario", "description",
        "input_schema", "output_schema", "trigger_condition",
        "execution_steps", "success_criteria", "failure_handling",
        "safety_constraints", "performance_constraints",
    ])
    def test_missing_required_field_raises(self, missing: str) -> None:
        data = _valid_agent_data()
        data.pop(missing)
        with pytest.raises(ValidationError):
            AgentSpec.model_validate(data)

    @pytest.mark.parametrize("bad_id", [
        "edu/push-question",       # 缺 scheme
        "agent:/edu/push-question",  # 单斜杠
        "agent://edu",             # 缺 name
        "http://edu/push-question",  # 错误 scheme
        "",                        # 空
    ])
    def test_invalid_agent_id_uri_raises(self, bad_id: str) -> None:
        data = _valid_agent_data()
        data["agent_id"] = bad_id
        with pytest.raises(ValidationError):
            AgentSpec.model_validate(data)

    @pytest.mark.parametrize("bad_version", ["1.0", "v1.0", "latest", ""])
    def test_invalid_version_raises(self, bad_version: str) -> None:
        data = _valid_agent_data()
        data["version"] = bad_version
        with pytest.raises(ValidationError):
            AgentSpec.model_validate(data)

    def test_invalid_scenario_raises(self) -> None:
        data = _valid_agent_data()
        data["scenario"] = "invalid"  # type: ignore[dict-item]
        with pytest.raises(ValidationError):
            AgentSpec.model_validate(data)


# ===========================================================================
# ToolSpec
# ===========================================================================

def _valid_tool_data() -> dict:
    return {
        "tool_id": "tool://edu/search-question",
        "description": "按知识点检索题目",
        "input_schema": {"knowledge_point_id": "str", "max_count": "int"},
        "output_schema": {"questions": "list"},
        "side_effects": "只读，不写数据库",
        "idempotent": True,
        "timeout": 30,
        "error_codes": ["NOT_FOUND", "TIMEOUT"],
    }


class TestToolSpec:
    def test_model_validate_success(self) -> None:
        spec = ToolSpec.model_validate(_valid_tool_data())
        assert spec.tool_id == "tool://edu/search-question"
        assert spec.idempotent is True
        assert spec.timeout == 30
        assert spec.error_codes == ["NOT_FOUND", "TIMEOUT"]

    def test_default_timeout(self) -> None:
        data = _valid_tool_data()
        data.pop("timeout")
        spec = ToolSpec.model_validate(data)
        assert spec.timeout == 30

    @pytest.mark.parametrize("missing", [
        "tool_id", "description", "input_schema", "output_schema",
        "side_effects", "idempotent", "error_codes",
    ])
    def test_missing_required_field_raises(self, missing: str) -> None:
        data = _valid_tool_data()
        data.pop(missing)
        with pytest.raises(ValidationError):
            ToolSpec.model_validate(data)

    @pytest.mark.parametrize("bad_id", [
        "edu/search-question",
        "tool:/edu/search-question",
        "tool://edu",
        "agent://edu/search-question",
        "",
    ])
    def test_invalid_tool_id_uri_raises(self, bad_id: str) -> None:
        data = _valid_tool_data()
        data["tool_id"] = bad_id
        with pytest.raises(ValidationError):
            ToolSpec.model_validate(data)


# ===========================================================================
# OrchestratorSpec
# ===========================================================================

def _valid_orchestrator_data() -> dict:
    return {
        "scenario_id": "scenario://self-study/chapter-learning",
        "trigger_condition": "学生打开章节学习",
        "module_orchestration": "PlanningModule -> TutorSubAgent -> EvaluationModule",
        "global_context": "读取短期记忆 + 中期记忆",
        "evaluation_metrics": "端到端成功率 >= 95%",
        "exception_strategy": "Sub Agent 失败重试 3 次后降级",
    }


class TestOrchestratorSpec:
    def test_model_validate_success(self) -> None:
        spec = OrchestratorSpec.model_validate(_valid_orchestrator_data())
        assert spec.scenario_id == "scenario://self-study/chapter-learning"
        assert "PlanningModule" in spec.module_orchestration

    @pytest.mark.parametrize("missing", [
        "scenario_id", "trigger_condition", "module_orchestration",
        "global_context", "evaluation_metrics", "exception_strategy",
    ])
    def test_missing_required_field_raises(self, missing: str) -> None:
        data = _valid_orchestrator_data()
        data.pop(missing)
        with pytest.raises(ValidationError):
            OrchestratorSpec.model_validate(data)

    @pytest.mark.parametrize("bad_id", [
        "self-study/chapter-learning",
        "scenario:/self-study/chapter-learning",
        "scenario://self-study",
        "agent://self-study/chapter-learning",
        "",
    ])
    def test_invalid_scenario_id_uri_raises(self, bad_id: str) -> None:
        data = _valid_orchestrator_data()
        data["scenario_id"] = bad_id
        with pytest.raises(ValidationError):
            OrchestratorSpec.model_validate(data)


# ===========================================================================
# generate CLI（Jinja2 渲染 + 写入）
# ===========================================================================

class TestGenerate:
    def test_generate_agent_writes_markdown(self, tmp_path: Path) -> None:
        out = generate(
            spec_type="agent",
            spec_id="agent://edu/diagnosis",
            output_dir=tmp_path,
        )
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "agent://edu/diagnosis" in content
        assert "## 输入 Schema" in content
        assert "## 输出 Schema" in content
        assert "## 触发条件" in content

    def test_generate_tool_writes_markdown(self, tmp_path: Path) -> None:
        out = generate(
            spec_type="tool",
            spec_id="tool://edu/search-question",
            output_dir=tmp_path,
        )
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "tool://edu/search-question" in content
        assert "## 幂等性" in content

    def test_generate_orchestrator_writes_markdown(self, tmp_path: Path) -> None:
        out = generate(
            spec_type="orchestrator",
            spec_id="scenario://self-study/chapter-learning",
            output_dir=tmp_path,
        )
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "scenario://self-study/chapter-learning" in content
        assert "## 模块编排" in content

    def test_generate_with_extra_fields(self, tmp_path: Path) -> None:
        out = generate(
            spec_type="agent",
            spec_id="agent://edu/diagnosis",
            output_dir=tmp_path,
            extra_fields={"description": "自定义描述"},
        )
        content = out.read_text(encoding="utf-8")
        assert "自定义描述" in content

    def test_generate_invalid_type_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="未知 spec 类型"):
            generate(
                spec_type="unknown",
                spec_id="agent://edu/x",
                output_dir=tmp_path,
            )

    def test_generate_renders_json_schema_block(self, tmp_path: Path) -> None:
        out = generate(
            spec_type="tool",
            spec_id="tool://edu/parse",
            output_dir=tmp_path,
            extra_fields={
                "input_schema": {"query": "str"},
                "output_schema": {"result": "str"},
            },
        )
        content = out.read_text(encoding="utf-8")
        # 确认 JSON block 被正确渲染
        assert json.dumps({"query": "str"}) in content or '"query": "str"' in content
