"""短期记忆（spec working-context-memory §3.1）。

- 30 分钟 TTL（可配）
- append：按 user_id 追加一条原文
- context_for：把该用户近 TTL 内的多条原文拼成字符串
- sweep_expired：清理过期条目
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Deque


@dataclass
class _Entry:
    text: str
    ts: float


@dataclass
class ShortTermMemory:
    """单会话短期记忆：默认 30 分钟 TTL。"""

    ttl_minutes: int = 30

    # user_id -> 最近写入条目（时间倒序不需要，保持写入顺序即可）
    _store: dict[str, Deque[_Entry]] = field(default_factory=lambda: defaultdict(deque))
    # 进程内最后写入时间，便于测试伪造"过期"
    _last_written: float = field(default_factory=lambda: time.time())

    # 内部时间源，方便测试注入
    _now: float = field(default_factory=lambda: time.time())

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------
    def append(self, user_id: str, text: str) -> None:
        """追加一条短期记忆。"""
        self._last_written = self._now
        self._store[user_id].append(_Entry(text=text, ts=self._now))

    def context_for(self, user_id: str) -> str:
        """返回该用户未过期的全部原文拼接（按写入顺序）。"""
        self.sweep_expired()
        return "\n".join(e.text for e in self._store.get(user_id, ()))

    def sweep_expired(self) -> int:
        """清理 TTL 外的条目，返回清理条数。"""
        ttl_sec = self.ttl_minutes * 60
        removed = 0
        for user_id, q in list(self._store.items()):
            while q and (self._now - q[0].ts) > ttl_sec:
                q.popleft()
                removed += 1
            if not q:
                self._store.pop(user_id, None)
        return removed

    # ------------------------------------------------------------------
    # 测试 hook
    # ------------------------------------------------------------------
    def _advance_clock(self, seconds: float) -> None:
        """把内部时钟推进 seconds 秒（仅测试用）。"""
        self._now += seconds
