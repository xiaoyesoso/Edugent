"""LLM 重试装饰器（retry）单元测试。

对应库使用约定 3：LLM 调用必须包 tenacity 重试。
"""
from __future__ import annotations

import asyncio

import pytest

from classmind.runtime.retry import with_retry


class TestRetry:
    def test_first_success_no_retry(self) -> None:
        """首次成功不重试。"""
        calls: list[int] = []

        @with_retry(max_attempts=3, max_wait=0)
        async def ok() -> str:
            calls.append(1)
            return "ok"

        result = asyncio.run(ok())
        assert result == "ok"
        assert len(calls) == 1

    def test_three_failures_raises(self) -> None:
        """连续 3 次失败后抛出异常。"""
        calls: list[int] = []

        @with_retry(max_attempts=3, max_wait=0)
        async def boom() -> None:
            calls.append(1)
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            asyncio.run(boom())
        assert len(calls) == 3

    def test_second_attempt_succeeds(self) -> None:
        """第二次成功（重试后成功）。"""
        calls: list[int] = []

        @with_retry(max_attempts=3, max_wait=0)
        async def flaky() -> str:
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("transient")
            return "recovered"

        result = asyncio.run(flaky())
        assert result == "recovered"
        assert len(calls) == 2

    def test_default_retry_works_on_sync(self) -> None:
        """@with_retry 直接装饰同步函数。"""
        calls: list[int] = []

        @with_retry
        def sync_ok() -> str:
            calls.append(1)
            return "sync-ok"

        assert sync_ok() == "sync-ok"
        assert len(calls) == 1

    def test_reraises_original_exception(self) -> None:
        """reraise=True 抛出原始异常类型。"""
        calls: list[int] = []

        @with_retry(max_attempts=2, max_wait=0)
        async def fail() -> None:
            calls.append(1)
            raise KeyError("missing")

        with pytest.raises(KeyError):
            asyncio.run(fail())
        assert len(calls) == 2
