"""token 计数（instrumentation）单元测试。

对应库使用约定 5：token 计数走 tiktoken。
"""
from __future__ import annotations

from classmind.evaluation.instrumentation import (
    count_tokens,
    count_tokens_in_messages,
)


class TestCountTokens:
    def test_chinese_text_returns_positive(self) -> None:
        """count_tokens("你好") 返回正整数。"""
        n = count_tokens("你好")
        assert isinstance(n, int)
        assert n > 0

    def test_empty_string_returns_zero(self) -> None:
        """count_tokens("") 返回 0。"""
        assert count_tokens("") == 0

    def test_none_text_returns_zero(self) -> None:
        """空值返回 0。"""
        assert count_tokens(None) == 0  # type: ignore[arg-type]

    def test_different_texts_different_token_counts(self) -> None:
        """不同文本 token 数不同。"""
        short = count_tokens("hi")
        long = count_tokens("This is a much longer sentence with many tokens.")
        assert short != long
        assert long > short

    def test_encoder_caching(self) -> None:
        """同一 model 多次调用应使用缓存编码器。"""
        from classmind.evaluation.instrumentation import _encoders, _get_encoder

        _get_encoder("gpt-4o")
        assert "gpt-4o" in _encoders
        # 再次获取应返回同一对象
        enc1 = _get_encoder("gpt-4o")
        enc2 = _get_encoder("gpt-4o")
        assert enc1 is enc2

    def test_unknown_model_falls_back(self) -> None:
        """未知 model 回退到 cl100k_base。"""
        n = count_tokens("hello", model="nonexistent-model-xyz")
        assert n > 0


class TestCountTokensInMessages:
    def test_messages_return_positive(self) -> None:
        """count_tokens_in_messages 返回 > 0。"""
        messages = [
            {"role": "system", "content": "你是一个数学老师"},
            {"role": "user", "content": "解方程 2x + 5 = 13"},
        ]
        total = count_tokens_in_messages(messages)
        assert total > 0

    def test_empty_messages_returns_zero(self) -> None:
        """空消息列表返回 0。"""
        assert count_tokens_in_messages([]) == 0

    def test_message_overhead(self) -> None:
        """每条消息额外 4 token overhead。"""
        messages = [{"role": "user", "content": "hi"}]
        content_tokens = count_tokens("user") + count_tokens("hi")
        total = count_tokens_in_messages(messages)
        # overhead = 4
        assert total == content_tokens + 4

    def test_more_messages_more_tokens(self) -> None:
        """消息越多 token 越多。"""
        one = count_tokens_in_messages([{"role": "user", "content": "hello"}])
        two = count_tokens_in_messages(
            [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi there"},
            ]
        )
        assert two > one
