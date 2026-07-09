"""LLM 工厂 - agentscope 2.0 真实 runtime 适配层（任务 1.7）。

职责：
- 提供统一的 ChatModel 创建接口，业务代码不直接 import 具体后端。
- 按环境变量优先级选择：DashScope > OpenAI > Ollama > Mock。
- 在无任何 API Key / 本地模型时回退到 MockChatModel，保证 demo 可跑通。

agentscope 2.0 ChatModel 构造约定（pip show agentscope 2.0.0）：
- DashScopeChatModel(credential, model, ...) — credential 必填
- OpenAIChatModel(credential, model, ...)    — credential 必填
- OllamaChatModel(model=..., credential=None) — credential 可选
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from classmind.runtime.retry import with_retry


@runtime_checkable
class ChatModel(Protocol):
    """统一 ChatModel 接口（duck-typed，兼容 agentscope 2.0 与 MockChatModel）。"""
    model_name: str

    async def __call__(self, messages: list[Any], **kwargs: Any) -> Any: ...


def get_default_model_name() -> str:
    """按环境变量优先级选择默认模型名。"""
    if os.environ.get("DASHSCOPE_API_KEY"):
        return os.environ.get("DASHSCOPE_MODEL", "qwen-plus")
    if os.environ.get("OPENAI_API_KEY"):
        return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    if os.environ.get("OLLAMA_HOST") or os.environ.get("OLLAMA_MODEL"):
        return os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
    return "mock-llm"


def _read_dashscope_key() -> str | None:
    """优先 DASHSCOPE_API_KEY，其次 QWEN_API_KEY。"""
    return os.environ.get("DASHSCOPE_API_KEY") or os.environ.get("QWEN_API_KEY")


def _auto_backend() -> str:
    if _read_dashscope_key():
        return "dashscope"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST") or os.environ.get("OLLAMA_MODEL"):
        return "ollama"
    return "mock"


def create_chat_model(
    backend: str | None = None,
    model_name: str | None = None,
    **kwargs: Any,
) -> ChatModel:
    """创建 ChatModel 实例（agentscope 2.0 后端或 MockChatModel）。"""
    backend = (backend or _auto_backend()).lower()
    chosen = model_name or get_default_model_name()

    if backend == "dashscope":
        # 阿里云通义 DashScope：使用 ClassMind 自实现的 ChatModel 绕开
        # agentscope 2.0 + 新版 OpenAI 客户端的 stream/stream_options 配对 bug。
        from classmind.runtime.dashscope_client import DashScopeChatModel
        return DashScopeChatModel(
            api_key=_read_dashscope_key() or "",
            model=chosen,
            **kwargs,
        )
    if backend == "openai":
        from agentscope.credential import OpenAICredential
        from agentscope.model import OpenAIChatModel
        return OpenAIChatModel(
            credential=OpenAICredential(api_key=os.environ.get("OPENAI_API_KEY", "")),
            model=chosen,
            **kwargs,
        )
    if backend == "ollama":
        from agentscope.model import OllamaChatModel
        return OllamaChatModel(model=chosen, **kwargs)
    if backend == "mock":
        return MockChatModel(model_name=chosen)
    raise ValueError(
        f"Unknown backend: {backend}. "
        f"Choose from dashscope / openai / ollama / mock"
    )


# ---------------------------------------------------------------------------
# Mock LLM - 规则化响应，用于无 API Key / 本地模型时跑通端到端 demo
# ---------------------------------------------------------------------------


@dataclass
class _MockResponse:
    text: str
    content: str = ""

    def __post_init__(self) -> None:
        if not self.content:
            self.content = self.text


class MockChatModel:
    """MockChatModel — 与 agentscope 2.0 ChatModel 兼容的 duck-typed 实现。"""

    def __init__(self, model_name: str = "mock-llm") -> None:
        self.model_name = model_name
        self._call_count = 0

    @with_retry
    async def __call__(self, messages: list[Any], **kwargs: Any) -> _MockResponse:
        self._call_count += 1
        last_user = _last_user_text(messages)
        text = self._rule_based_response(last_user)
        return _MockResponse(text=text)

    def _rule_based_response(self, prompt: str) -> str:
        p = prompt or ""
        # 匹配顺序：最具体的任务特征（pushed_questions > explanation+confidence > related_concepts > knowledge_points）
        if "pushed_questions" in p:
            return (
                '{"pushed_questions": ['
                '{"id": "q1", "stem": "解方程 2x + 5 = 13", "difficulty": "easy"}, '
                '{"id": "q2", "stem": "解方程 3(x-1) = 6", "difficulty": "medium"}'
                ']}'
            )
        if "confidence" in p and "explanation" in p:
            return (
                '{"explanation": "解一元一次方程的步骤：1) 移项 2) 合并同类项 3) 系数化为1", '
                '"source": "人教版七年级上册 P82", "confidence": 0.92}'
            )
        if "related_concepts" in p and "prerequisites" in p:
            return (
                '{"related_concepts": ["方程的解", "等式性质", "移项规则"], '
                '"prerequisites": ["整式运算"]}'
            )
        if "knowledge_points" in p and "answer_struct" in p:
            return (
                '{"knowledge_points": ["一元一次方程"], '
                '"question_type": "解方程", "difficulty": "easy", '
                '"answer_struct": {"steps": ["移项", "合并同类项", "系数化为1"]}}'
            )
        return f"[mock-llm] 收到 prompt，长度={len(p)}"


def _last_user_text(messages: list[Any]) -> str:
    """提取最后一条用户消息文本。"""
    for m in reversed(list(messages)):
        if isinstance(m, dict):
            content = m.get("content") or ""
        else:
            content = getattr(m, "content", "") or ""
        if content:
            return str(content)
    return ""
