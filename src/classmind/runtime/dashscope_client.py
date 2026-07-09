"""ClassMind 自己的 DashScope ChatModel 实现。

绕开 agentscope 2.0 + 新版 OpenAI 客户端的 stream/stream_options 配对 bug，
直接用 openai AsyncClient 打兼容端点。

对外实现与 agentscope ChatModel 一致的接口：
- `model` 属性：模型名
- `__call__(messages, **kwargs) -> ChatResponse` 或 AsyncGenerator
- 返回的 ChatResponse 兼容 agentscope.model.ChatResponse（带 .text/.content/.usage）
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

import openai


class _ChatResponse:
    """兼容 agentscope.model.ChatResponse 的最小子集。"""

    def __init__(
        self,
        text: str,
        usage: dict[str, int] | None = None,
        id: str | None = None,
        created_at: str | None = None,
    ) -> None:
        self.id = id or f"chatcmpl-{uuid.uuid4().hex[:24]}"
        self.text = text
        self.content = text
        self.usage = usage or {}
        self.created_at = created_at or datetime.utcnow().isoformat()
        self.metadata: dict[str, Any] = {}

    def __repr__(self) -> str:
        return f"_ChatResponse(text={self.text[:80]!r}, usage={self.usage})"


class DashScopeChatModel:
    """ClassMind 自己的 DashScope ChatModel。"""

    BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "qwen-plus",
        base_url: str | None = None,
        **kwargs: Any,
    ) -> None:
        self.model = model
        self.api_key = (
            api_key
            or os.environ.get("DASHSCOPE_API_KEY")
            or os.environ.get("QWEN_API_KEY")
            or ""
        )
        self.base_url = base_url or self.BASE_URL
        self._client = openai.AsyncClient(
            api_key=self.api_key,
            base_url=self.base_url,
        )
        self._default_kwargs = kwargs

    # ------------------------------------------------------------------
    # 兼容 agentscope ChatModel 的调用协议
    # ------------------------------------------------------------------
    async def __call__(
        self,
        messages: list[Any],
        **kwargs: Any,
    ) -> _ChatResponse | AsyncGenerator[_ChatResponse, None]:
        stream = bool(kwargs.pop("stream", False))
        merged = {**self._default_kwargs, **kwargs}
        merged.setdefault("stream_options", {"include_usage": True})

        formatted = _format_messages(messages)

        if stream:
            return self._stream(formatted, merged)
        return await self._invoke(formatted, merged)

    # ------------------------------------------------------------------
    async def _invoke(
        self,
        messages: list[dict[str, Any]],
        kwargs: dict[str, Any],
    ) -> _ChatResponse:
        # 关键：不显式传 stream / stream_options（DashScope 严格模式会要求同时设置，
        # 但 openai 客户端 v2.x 在显式传 stream=False 时会发校验；让客户端走默认非流）。
        merged = {"model": self.model, "messages": messages, **kwargs}
        merged.pop("stream", None)
        merged.pop("stream_options", None)
        resp = await self._client.chat.completions.create(**merged)
        choice = resp.choices[0]
        text = choice.message.content or ""
        usage = _extract_usage(resp)
        return _ChatResponse(
            text=text,
            usage=usage,
            id=getattr(resp, "id", None),
            created_at=str(getattr(resp, "created", "")) or None,
        )

    async def _stream(
        self,
        messages: list[dict[str, Any]],
        kwargs: dict[str, Any],
    ) -> AsyncGenerator[_ChatResponse, None]:
        merged = {"model": self.model, "messages": messages, "stream": True, **kwargs}
        resp = await self._client.chat.completions.create(**merged)
        async for chunk in resp:
            if not chunk.choices:
                # 流末尾的 usage chunk
                usage = _extract_usage(chunk)
                if usage:
                    yield _ChatResponse(text="", usage=usage)
                continue
            delta = chunk.choices[0].delta
            text = getattr(delta, "content", None) or ""
            if text:
                yield _ChatResponse(text=text)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _format_messages(messages: list[Any]) -> list[dict[str, Any]]:
    """agentscope Msg / dict / str → OpenAI 风格 dict。"""
    out: list[dict[str, Any]] = []
    for m in messages:
        if isinstance(m, dict):
            role = m.get("role", "user")
            content = m.get("content", "")
            if isinstance(content, list):
                # agentscope 风格 [{type:text, text:...}] → 拼接
                content = "".join(
                    blk.get("text", "") if isinstance(blk, dict) else str(blk)
                    for blk in content
                )
            out.append({"role": role, "content": str(content)})
        else:
            # Msg 对象
            role = getattr(m, "role", "user")
            content = getattr(m, "content", "")
            if isinstance(content, list):
                content = "".join(
                    getattr(blk, "text", "") or (blk.get("text", "") if isinstance(blk, dict) else "")
                    for blk in content
                )
            out.append({"role": role, "content": str(content)})
    return out


def _extract_usage(resp: Any) -> dict[str, int]:
    usage = getattr(resp, "usage", None)
    if usage is None:
        return {}
    return {
        "input_tokens": getattr(usage, "prompt_tokens", 0) or 0,
        "output_tokens": getattr(usage, "completion_tokens", 0) or 0,
        "total_tokens": getattr(usage, "total_tokens", 0) or 0,
    }
