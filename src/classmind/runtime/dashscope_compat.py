"""阿里云 DashScope 兼容端点 ChatModel 适配器。

agentscope 2.0 内置 `DashScopeChatModel` / `OpenAIChatModel` 都不自动补
`stream_options`，但新版 OpenAI Python 客户端对 DashScope 兼容端点要求
`stream` 与 `stream_options` 必须同时显式设置。

本模块在 `OpenAIChatModel` 基础上强制补 `stream_options={"include_usage": True}`，
并把请求打到 `https://dashscope.aliyuncs.com/compatible-mode/v1`。
"""
from __future__ import annotations

from typing import Any, AsyncGenerator

from agentscope.model import OpenAIChatModel
from agentscope.model._openai_chat._model import ChatResponse

from classmind.runtime.retry import with_retry


class _DashScopeCompatChatModel(OpenAIChatModel):
    """DashScope 兼容端点的 ChatModel。"""

    def __init__(self, api_key: str, model: str, **kwargs: Any) -> None:
        from agentscope.credential import OpenAICredential

        super().__init__(
            credential=OpenAICredential(
                api_key=api_key,
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            ),
            model=model,
            **kwargs,
        )

    @with_retry
    async def _call_api(  # type: ignore[override]
        self,
        model_name: str,
        messages: list[Any],
        tools: list[dict] | None = None,
        tool_choice: Any = None,
        **generate_kwargs: Any,
    ) -> ChatResponse | AsyncGenerator[ChatResponse, None]:
        # 关键：stream/stream_options 必须同时设置（DashScope 严格校验）
        generate_kwargs.setdefault(
            "stream_options",
            {"include_usage": True},
        )
        return await super()._call_api(
            model_name=model_name,
            messages=messages,
            tools=tools,
            tool_choice=tool_choice,
            **generate_kwargs,
        )
