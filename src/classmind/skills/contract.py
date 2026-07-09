"""Skill schema 校验（spec §3.6 输入输出契约校验）。

支持的类型标记：
- "str"   -> str
- "int"   -> int
- "float" -> float
- "bool"  -> bool
- "list"  -> list / tuple
- "dict"  -> dict
- "any"   -> 任意

非 dict / 缺字段 / 类型不匹配时抛 `ContractError`，调用方应捕获并结构化返回，
避免污染 Orchestrator 主流程。
"""
from __future__ import annotations

from typing import Any, Mapping

from pydantic import BaseModel, Field, field_validator


_TYPE_MAP: dict[str, tuple[type | tuple[type, ...], ...]] = {  # type: ignore[valid-type]
    "str": (str,),
    "int": (int,),
    "float": (float, int),  # int 视为合法 float
    "bool": (bool,),
    "list": (list, tuple),
    "dict": (dict,),
    "any": (object,),
}


class ContractError(ValueError):
    """skill 输入 / 输出契约违反。"""


def _coerce_type(t: str) -> tuple[type | tuple[type, ...], ...]:
    if t not in _TYPE_MAP:
        raise ContractError(f"unknown schema type: {t!r}")
    return _TYPE_MAP[t]


def _check(value: Any, t: str, *, field: str, where: str) -> None:
    types = _coerce_type(t)
    # bool 是 int 的子类，做特殊判断
    if t == "bool" and not isinstance(value, bool):
        raise ContractError(f"{where}: field {field!r} expected bool, got {type(value).__name__}")
    if t == "int" and isinstance(value, bool):
        raise ContractError(f"{where}: field {field!r} expected int, got bool")
    if not isinstance(value, types):
        raise ContractError(
            f"{where}: field {field!r} expected {t}, got {type(value).__name__}",
        )


def _ensure_mapping(payload: Any, where: str) -> Mapping[str, Any]:
    if not isinstance(payload, Mapping):
        raise ContractError(f"{where}: payload must be a mapping, got {type(payload).__name__}")
    return payload


def validate_input(schema: Mapping[str, str], payload: Mapping[str, Any] | Any) -> None:
    """校验输入。schema 缺字段 → 报错；payload 多字段不报错（保留扩展性）。"""
    p = _ensure_mapping(payload, "input")
    for field_name, t in schema.items():
        if field_name not in p:
            raise ContractError(f"input: missing required field {field_name!r}")
        _check(p[field_name], t, field=field_name, where="input")


def validate_output(schema: Mapping[str, str], payload: Mapping[str, Any] | Any) -> None:
    """校验输出。"""
    p = _ensure_mapping(payload, "output")
    for field_name, t in schema.items():
        if field_name not in p:
            raise ContractError(f"output: missing required field {field_name!r}")
        _check(p[field_name], t, field=field_name, where="output")


# ---------------------------------------------------------------------------
# Sub Agent 标准接口（PRD §8.3 / spec sub-agents-tools delta）
# ---------------------------------------------------------------------------


class AgentInterface(BaseModel):
    """Sub Agent 标准接口（PRD §8.3）。

    所有 Sub Agent 与 Tools 必须暴露此接口，用于跨场景注册 / 调用 / 监控。
    """

    agent_id: str = Field(description="URI 格式，如 agent://edu/push-question")
    version: str = Field(description="语义化版本，如 1.0.0")
    input_schema: dict[str, Any] = Field(description="JSON Schema 描述输入")
    output_schema: dict[str, Any] = Field(description="JSON Schema 描述输出")
    error_codes: list[str] = Field(default_factory=list, description="所有可能的错误码")
    events: list[str] = Field(default_factory=list, description="回调事件列表")

    @field_validator("agent_id")
    @classmethod
    def _agent_id_must_be_uri(cls, v: str) -> str:
        if not v.startswith("agent://"):
            raise ValueError("agent_id must start with 'agent://'")
        return v


class SkillContract(AgentInterface):
    """Skill 契约，继承 AgentInterface 以自动满足标准接口（向后兼容）。

    额外字段 `name` 用于在 SkillRegistry 中标识 skill（与 SkillDescription.name 对齐）。
    """

    name: str = Field(description="skill 唯一名，如 question_parser")
