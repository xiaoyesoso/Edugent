"""Tool 基类与公共辅助。"""
from __future__ import annotations

import json
from typing import Any

from agentscope.tool import ToolBase, ToolChunk
from agentscope.message import TextBlock
from agentscope.message import ToolResultState
from agentscope.permission import (
    PermissionContext,
    PermissionDecision,
    PermissionBehavior,
)


class ReadOnlyToolBase(ToolBase):
    """只读工具基类：默认允许所有调用。"""

    is_read_only: bool = True
    is_concurrency_safe: bool = True

    async def check_permissions(
        self,
        tool_input: dict[str, Any],
        context: PermissionContext,
    ) -> PermissionDecision:
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Read-only tool allowed.",
        )


def json_chunk(data: Any) -> ToolChunk:
    """把任意数据序列化为 JSON ToolChunk。"""
    return ToolChunk(
        content=[TextBlock(text=json.dumps(data, ensure_ascii=False, default=str))],
        state=ToolResultState.RUNNING,
        is_last=True,
    )
