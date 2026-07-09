"""评估模块 - 端到端 + 过程指标事件 schema（任务 1.5）。

对应 spec `agent-evaluation`：
- `E2EEvent`：端到端任务事件（每任务一条，1 分钟内写入）。
- `StepEvent`：单步事件（规划 / Sub Agent / skill 调用 / 记忆读写）。
- `PromptSnapshot`：失败下钻需要的 prompt 摘要（不存全文，只存 hash + 摘要 + 关键 token）。
- `MetricQuery`：聚合查询参数。
"""
from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any


# ---------------------------------------------------------------------------
# 枚举
# ---------------------------------------------------------------------------
class E2EOutcome(str, enum.Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class StepKind(str, enum.Enum):
    PLANNING = "planning"
    SUB_AGENT = "sub_agent"
    SKILL = "skill"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    LLM_CALL = "llm_call"
    RETRY = "retry"


class StepStatus(str, enum.Enum):
    OK = "ok"
    FAILURE = "failure"
    SKIPPED = "skipped"


class FailureCategory(str, enum.Enum):
    """失败原因分类（用于 Top 5 聚合）。"""
    LLM_ERROR = "llm_error"
    JSON_PARSE = "json_parse"
    TIMEOUT = "timeout"
    KG_NOT_FOUND = "kg_not_found"
    VALIDATION = "validation"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# 事件数据类
# ---------------------------------------------------------------------------
def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


@dataclass
class PromptSnapshot:
    """prompt 摘要：hash + 文本摘要（不存全文，避免膨胀）。"""
    hash: str  # sha256
    template: str  # prompt 模板（短）
    excerpt: str  # 截前 256 字符
    input_tokens: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StepEvent:
    """单步事件（埋点）。"""
    step_id: str = field(default_factory=lambda: _new_id("step"))
    trace_id: str = ""
    kind: StepKind = StepKind.SUB_AGENT
    name: str = ""  # Sub Agent / skill / etc.
    status: StepStatus = StepStatus.OK
    started_at: float = 0.0  # epoch seconds
    ended_at: float | None = None
    duration_ms: int = 0
    retry_count: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    error: str | None = None
    failure_category: FailureCategory | None = None
    prompt: PromptSnapshot | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        d["status"] = self.status.value
        if self.failure_category is not None:
            d["failure_category"] = self.failure_category.value
        else:
            d["failure_category"] = None
        return d


@dataclass
class E2EEvent:
    """端到端任务事件（每任务一条）。"""
    event_id: str = field(default_factory=lambda: _new_id("e2e"))
    trace_id: str = ""
    task_id: str = ""
    scenario: str = "self_study"
    user_id: str | None = None
    outcome: E2EOutcome = E2EOutcome.SUCCESS
    started_at: float = 0.0
    ended_at: float = 0.0
    duration_ms: int = 0
    skills_used: list[str] = field(default_factory=list)
    sub_agents_used: list[str] = field(default_factory=list)
    step_count: int = 0
    retry_count: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    failure_category: FailureCategory | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["outcome"] = self.outcome.value
        if self.failure_category is not None:
            d["failure_category"] = self.failure_category.value
        else:
            d["failure_category"] = None
        return d


@dataclass
class MetricQuery:
    """聚合查询参数。"""
    window: str = "day"  # day / week
    scenario: str | None = None  # None 表示全场景
    start_ts: float | None = None
    end_ts: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
