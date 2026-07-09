"""中期记忆（spec working-context-memory §3.2）。

- 24h TTL（可配）
- 记录：错题、薄弱知识点、最近 5 次交互
- 跨会话读取（同一 user_id 在不同 session_id 也能拿到）
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Deque


@dataclass
class _Interaction:
    question: str
    is_correct: bool
    ts: float
    knowledge_points: list[str] = field(default_factory=list)


@dataclass
class MediumTermMemory:
    """24h 内的错题、薄弱知识点、最近 5 次交互。"""

    ttl_hours: int = 24
    max_recent: int = 5

    _store: dict[str, Deque[_Interaction]] = field(
        default_factory=lambda: defaultdict(deque),
    )
    _now: float = field(default_factory=lambda: time.time())

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------
    def record_interaction(
        self,
        user_id: str,
        *,
        question: str,
        is_correct: bool = True,
        knowledge_points: list[str] | None = None,
    ) -> None:
        self._store[user_id].append(
            _Interaction(
                question=question,
                is_correct=is_correct,
                ts=self._now,
                knowledge_points=list(knowledge_points or []),
            )
        )

    # ------------------------------------------------------------------
    # 读取
    # ------------------------------------------------------------------
    def context_for(self, user_id: str) -> dict[str, Any]:
        """返回该用户未过期交互的聚合视图。

        - `recent_interactions`: 最近 max_recent 次的问题列表（按时间顺序）
        - `recent_wrong_questions`: 错题列表
        - `weak_points`: 薄弱知识点（错题里出现过的 kp 聚合，按频次降序）
        """
        self.sweep_expired()
        interactions = list(self._store.get(user_id, ()))
        recent = interactions[-self.max_recent :]
        wrong = [it.question for it in interactions if not it.is_correct]

        # 薄弱知识点：错题涉及 kp 频次降序
        kp_counter: dict[str, int] = defaultdict(int)
        for it in interactions:
            if not it.is_correct:
                for kp in it.knowledge_points:
                    kp_counter[kp] += 1
        weak_points = [kp for kp, _ in sorted(kp_counter.items(), key=lambda kv: -kv[1])]

        return {
            "recent_interactions": [it.question for it in recent],
            "recent_wrong_questions": wrong,
            "weak_points": weak_points,
        }

    # ------------------------------------------------------------------
    # 维护
    # ------------------------------------------------------------------
    def sweep_expired(self) -> int:
        ttl_sec = self.ttl_hours * 3600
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
        self._now += seconds
