"""Sub Agent 标准接口测试（PRD §8.3 / spec sub-agents-tools delta）。

覆盖场景：
- AgentInterface.model_validate 用完整数据成功
- 缺 agent_id 时抛 ValidationError
- agent_id 格式校验（必须以 agent:// 开头）
- SkillContract 向后兼容（继承 AgentInterface，自动满足必填字段）
- 错误码列表非空时可以被读取
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from classmind.skills.contract import AgentInterface, SkillContract


# ===========================================================================
# 完整数据
# ===========================================================================

_FULL_INTERFACE_DICT: dict = {
    "agent_id": "agent://edu/push-question",
    "version": "1.0.0",
    "input_schema": {
        "type": "object",
        "required": ["topic"],
        "properties": {"topic": {"type": "string"}},
    },
    "output_schema": {
        "type": "object",
        "required": ["answer"],
        "properties": {"answer": {"type": "string"}},
    },
    "error_codes": ["E_PARSE", "E_TIMEOUT"],
    "events": ["on_complete", "on_error"],
}


class TestAgentInterfaceValidate:
    """Scenario: 标准接口校验。"""

    def test_model_validate_success(self) -> None:
        """WHEN 用完整数据校验 THEN AgentInterface.model_validate 成功。"""
        iface = AgentInterface.model_validate(_FULL_INTERFACE_DICT)
        assert iface.agent_id == "agent://edu/push-question"
        assert iface.version == "1.0.0"
        assert iface.input_schema["required"] == ["topic"]
        assert iface.output_schema["required"] == ["answer"]

    def test_model_validate_with_defaults(self) -> None:
        """error_codes / events 缺省时为空列表。"""
        minimal = {
            "agent_id": "agent://edu/tutor",
            "version": "0.1.0",
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
        }
        iface = AgentInterface.model_validate(minimal)
        assert iface.error_codes == []
        assert iface.events == []


# ===========================================================================
# 缺 agent_id
# ===========================================================================


class TestAgentIdRequired:
    """Scenario: agent_id 为必填字段。"""

    def test_missing_agent_id_raises(self) -> None:
        """WHEN 缺 agent_id THEN 抛 ValidationError。"""
        data = dict(_FULL_INTERFACE_DICT)
        del data["agent_id"]
        with pytest.raises(ValidationError) as exc_info:
            AgentInterface.model_validate(data)
        # 确认是 agent_id 字段缺失
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("agent_id",) for e in errors)


# ===========================================================================
# agent_id 格式校验
# ===========================================================================


class TestAgentIdFormat:
    """Scenario: agent_id 必须以 agent:// 开头。"""

    def test_invalid_prefix_raises(self) -> None:
        """WHEN agent_id 不以 agent:// 开头 THEN 抛 ValidationError。"""
        data = dict(_FULL_INTERFACE_DICT, agent_id="edu/push-question")
        with pytest.raises(ValidationError) as exc_info:
            AgentInterface.model_validate(data)
        errors = exc_info.value.errors()
        assert any(
            e["loc"] == ("agent_id",) and "agent://" in e["msg"] for e in errors
        )

    def test_valid_prefix_accepted(self) -> None:
        """WHEN agent_id 以 agent:// 开头 THEN 校验通过。"""
        data = dict(_FULL_INTERFACE_DICT, agent_id="agent://edu/knowledge-graph")
        iface = AgentInterface.model_validate(data)
        assert iface.agent_id == "agent://edu/knowledge-graph"


# ===========================================================================
# SkillContract 向后兼容
# ===========================================================================


class TestSkillContractBackwardCompat:
    """Scenario: 接口向后兼容。

    现有 SkillContract 实例被创建时 SHALL 自动满足 AgentInterface 的所有必填字段。
    """

    def test_skill_contract_inherits_agent_interface(self) -> None:
        """SkillContract 是 AgentInterface 的子类。"""
        assert issubclass(SkillContract, AgentInterface)

    def test_skill_contract_satisfies_all_required_fields(self) -> None:
        """WHEN 创建 SkillContract 实例 THEN 自动满足 AgentInterface 必填字段。"""
        sc = SkillContract.model_validate(
            {
                "name": "question_parser",
                "agent_id": "agent://edu/question-parser",
                "version": "1.2.0",
                "input_schema": {"type": "object", "required": ["question"]},
                "output_schema": {"type": "object", "required": ["parsed"]},
                "error_codes": ["E_PARSE"],
                "events": ["on_parsed"],
            }
        )
        # 继承的字段全部可访问
        assert sc.agent_id == "agent://edu/question-parser"
        assert sc.version == "1.2.0"
        assert sc.name == "question_parser"

    def test_skill_contract_validates_agent_id(self) -> None:
        """SkillContract 同样校验 agent_id 格式。"""
        with pytest.raises(ValidationError):
            SkillContract.model_validate(
                {
                    "name": "bad",
                    "agent_id": "not-a-uri",
                    "version": "1.0.0",
                    "input_schema": {},
                    "output_schema": {},
                }
            )


# ===========================================================================
# 错误码暴露
# ===========================================================================


class TestErrorCodesExposure:
    """Scenario: 错误码暴露。

    error_codes 列表非空时可以被读取。
    """

    def test_error_codes_non_empty(self) -> None:
        """WHEN error_codes 非空 THEN 可被读取。"""
        iface = AgentInterface.model_validate(_FULL_INTERFACE_DICT)
        assert iface.error_codes == ["E_PARSE", "E_TIMEOUT"]
        assert len(iface.error_codes) == 2

    def test_error_codes_in_skill_contract(self) -> None:
        """SkillContract 的 error_codes 同样可读。"""
        sc = SkillContract.model_validate(
            {
                "name": "tutor",
                "agent_id": "agent://edu/tutor",
                "version": "2.0.0",
                "input_schema": {},
                "output_schema": {},
                "error_codes": ["E_LLM_DOWN", "E_NO_CONTEXT"],
            }
        )
        assert sc.error_codes == ["E_LLM_DOWN", "E_NO_CONTEXT"]
