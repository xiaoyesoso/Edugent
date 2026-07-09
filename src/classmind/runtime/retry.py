"""LLM 调用重试装饰器（任务 1.7 / 库使用约定 3）。

所有 LLM 调用必须包 tenacity 重试：
- 默认 `stop_after_attempt(3)` + `wait_exponential(multiplier=1, min=0, max=10)` + `reraise=True`。
- 支持同步与异步函数（tenacity 自动识别 coroutine function）。
"""
from __future__ import annotations

import logging

from tenacity import (
    before_sleep_log,
    retry,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# 默认重试配置：3 次尝试，指数退避 0-10s
DEFAULT_RETRY = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=0, max=10),
    reraise=True,
    before_sleep=before_sleep_log(logger, logging.WARNING),
)


def with_retry(func=None, *, max_attempts: int = 3, max_wait: float = 10):
    """LLM 调用重试装饰器。

    用法：
        @with_retry
        async def call_llm(...): ...

        或自定义参数：
        @with_retry(max_attempts=5)
        async def call_llm(...): ...
    """
    if func is not None:
        # 直接装饰器用法 @with_retry
        return DEFAULT_RETRY(func)

    # 带参数用法 @with_retry(max_attempts=5)
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=0, max=max_wait),
        reraise=True,
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
