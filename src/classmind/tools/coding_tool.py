"""Python 代码执行 Tool（教学可视化 / 验证用）。"""
from __future__ import annotations

from typing import Any

from classmind.runtime.sandbox import execute_in_sandbox
from classmind.tools.base import ToolBase, json_chunk


class PythonExecuteTool(ToolBase):
    """在 RestrictedPython 沙箱中执行 Python 代码并返回输出。"""

    name: str = "python_execute"
    description: str = (
        "Execute Python code in a restricted sandbox. "
        "Use this to generate numeric results, simple tables, or matplotlib plots "
        "(matplotlib must be injected by the caller). "
        "Returns stdout and execution status."
    )
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python source code to execute.",
            },
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds (default 5).",
                "default": 5,
            },
        },
        "required": ["code"],
    }
    is_read_only: bool = True
    is_concurrency_safe: bool = True

    async def check_permissions(self, tool_input: dict[str, Any], context: Any) -> Any:
        from agentscope.permission import (
            PermissionDecision,
            PermissionBehavior,
        )
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Python sandbox execution allowed (read-only, restricted).",
        )

    async def call(self, code: str, timeout: int = 5) -> Any:
        result = execute_in_sandbox(code, timeout=timeout)
        return json_chunk(result.model_dump())
