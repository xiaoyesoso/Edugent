"""classmind.memory — 短 / 中 / 长期三级记忆实现（spec working-context-memory）。

设计原则：
- 三级记忆均使用进程内 store；后续可替换为 Redis / KV / 向量库。
- 每级记忆暴露纯函数式 API：`append / record / update_profile / context_for / get_profile`。
- 三级记忆与 `core_loop.MemoryModule` 配合，由 Orchestrator 统一调度。
"""
from __future__ import annotations

from classmind.memory.long_term import LongTermMemory
from classmind.memory.medium_term import MediumTermMemory
from classmind.memory.short_term import ShortTermMemory

__all__ = ["LongTermMemory", "MediumTermMemory", "ShortTermMemory"]
