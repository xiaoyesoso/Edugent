"""SkillDescription — 注册时生成的 skill 元数据。

字段遵循 spec 「自动生成可被 Orchestrator 调用的 skill 描述（输入输出 schema、调用约束、监控埋点）」。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping


@dataclass(frozen=True)
class SkillDescription:
    """Sub Agent 注册时生成的 skill 描述。

    - `name`: skill 唯一名
    - `input_schema` / `output_schema`: 字段名 -> 类型标记
        支持的标记：`"str"` / `"int"` / `"float"` / `"bool"` / `"list"` / `"dict"` / `"any"`
    - `module`: 实现 Sub Agent（任何 `async def run(ctx)` 对象）
    - `invoker`: 可选独立调用入口，默认 = `module.run`
    - `constraints`: 调用约束（QPS、timeout_ms、retry 等）
    - `monitoring`: 监控埋点配置（sink 名、是否 emit step 事件）
    """

    name: str
    input_schema: Mapping[str, str]
    output_schema: Mapping[str, str]
    module: Any
    invoker: Callable[..., Any] | None = None
    constraints: dict[str, Any] = field(default_factory=dict)
    monitoring: dict[str, Any] = field(default_factory=dict)

    def call(self, ctx: Any) -> Any:
        """调用 skill。返回 Sub Agent 的实际结果（不做 schema 转换）。"""
        if self.invoker is not None:
            return self.invoker(ctx)
        return self.module.run(ctx)
