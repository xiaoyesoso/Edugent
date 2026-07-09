"""SDD Spec 模型定义（对齐 PRD §9.3 Spec 模板）。

- AgentSpec  → PRD §9.3.1
- ToolSpec   → PRD §9.3.2
- OrchestratorSpec → PRD §9.3.3

所有模型使用 Pydantic v2 API，ID 字段做 URI 格式校验。
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# URI scheme 白名单
_URI_PATTERNS: dict[str, re.Pattern[str]] = {
    "agent": re.compile(r"^agent://[\w\-]+/[\w\-]+$"),
    "tool": re.compile(r"^tool://[\w\-]+/[\w\-]+$"),
    "scenario": re.compile(r"^scenario://[\w\-]+/[\w\-]+$"),
}

# 语义化版本正则：MAJOR.MINOR.PATCH（可选 v 前缀）
_SEMVER_RE = re.compile(r"^v?\d+\.\d+\.\d+$")


class AgentSpec(BaseModel):
    """Agent Spec 模型（PRD §9.3.1）。

    描述一个 Agent 的输入输出、触发条件、执行步骤、成功 / 失败 / 安全 / 性能约束。
    """

    agent_id: str = Field(..., description="全局唯一标识，URI 格式如 agent://edu/push-question")
    version: str = Field(..., description="语义化版本，如 v1.0.0")
    scenario: Literal["self_study", "generic"] = Field(
        ..., description="所属场景：自学 / 通用",
    )
    description: str = Field(..., description="一句话功能描述")
    input_schema: dict[str, Any] = Field(..., description="输入 Schema、字段类型、示例")
    output_schema: dict[str, Any] = Field(..., description="输出 Schema、字段类型、示例")
    trigger_condition: str = Field(..., description="Orchestrator 调用该 Agent 的条件")
    execution_steps: list[str] = Field(..., description="内部子流程或工具调用链")
    success_criteria: str = Field(..., description="任务成功判定标准")
    failure_handling: str = Field(..., description="重试、降级、告警策略")
    safety_constraints: str = Field(..., description="内容安全、客观性、适龄性要求")
    performance_constraints: str = Field(..., description="响应时间、Token 上限、并发要求")

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, v: str) -> str:
        if not _URI_PATTERNS["agent"].match(v):
            raise ValueError(
                f"agent_id 必须为 URI 格式 'agent://<scope>/<name>'，got: {v!r}",
            )
        return v

    @field_validator("version")
    @classmethod
    def _validate_version(cls, v: str) -> str:
        if not _SEMVER_RE.match(v):
            raise ValueError(
                f"version 必须为语义化版本（如 v1.0.0 或 1.0.0），got: {v!r}",
            )
        return v


class ToolSpec(BaseModel):
    """Tool Spec 模型（PRD §9.3.2）。

    描述一个工具的输入输出、副作用、幂等性、超时与错误码。
    """

    tool_id: str = Field(..., description="全局唯一标识，URI 格式如 tool://edu/search-question")
    description: str = Field(..., description="一句话功能描述")
    input_schema: dict[str, Any] = Field(..., description="输入 Schema、字段、类型、约束、示例")
    output_schema: dict[str, Any] = Field(..., description="输出 Schema、字段、类型、约束、示例")
    side_effects: str = Field(..., description="是否读写数据库、调用外部服务")
    idempotent: bool = Field(..., description="是否幂等")
    timeout: int = Field(default=30, description="默认超时时间（秒）")
    error_codes: list[str] = Field(..., description="所有可能的错误码与含义")

    @field_validator("tool_id")
    @classmethod
    def _validate_tool_id(cls, v: str) -> str:
        if not _URI_PATTERNS["tool"].match(v):
            raise ValueError(
                f"tool_id 必须为 URI 格式 'tool://<scope>/<name>'，got: {v!r}",
            )
        return v


class OrchestratorSpec(BaseModel):
    """Orchestrator Spec 模型（PRD §9.3.3）。

    描述场景级的模块编排、全局上下文、评估指标与异常策略。
    """

    scenario_id: str = Field(
        ..., description="场景唯一标识，如 scenario://self-study/chapter-learning",
    )
    trigger_condition: str = Field(..., description="用户行为或系统事件触发条件")
    module_orchestration: str = Field(..., description="模块顺序、依赖、分支条件")
    global_context: str = Field(..., description="需要读取的 Memory / Context")
    evaluation_metrics: str = Field(..., description="端到端与过程指标")
    exception_strategy: str = Field(..., description="模块失败、超时、工具不可用的处理")

    @field_validator("scenario_id")
    @classmethod
    def _validate_scenario_id(cls, v: str) -> str:
        if not _URI_PATTERNS["scenario"].match(v):
            raise ValueError(
                f"scenario_id 必须为 URI 格式 'scenario://<scope>/<name>'，got: {v!r}",
            )
        return v
