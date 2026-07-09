"""classmind.skills — 工具 skill 化样板间（spec sub-agents-tools §3.6）。

设计目标：
- 统一 skill 的注册 / 调用 / 监控协议
- 注册一个 Sub Agent 时自动生成可被 Orchestrator 调用的 skill 描述
  （name / input_schema / output_schema / 调用约束 / 监控埋点）
- 调用层自动完成：参数 schema 校验、调用耗时埋点、异常结构化
"""
from __future__ import annotations

from classmind.skills.contract import (
    AgentInterface,
    ContractError,
    SkillContract,
    validate_input,
    validate_output,
)
from classmind.skills.description import SkillDescription
from classmind.skills.registry import SkillRegistry

__all__ = [
    "AgentInterface",
    "ContractError",
    "SkillContract",
    "SkillDescription",
    "SkillRegistry",
    "validate_input",
    "validate_output",
]
