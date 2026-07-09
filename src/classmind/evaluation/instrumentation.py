"""评估采集 - 在 Sub Agent / Pipeline 执行时自动打点（任务 2.1）。

提供两个便捷函数：
- `instrument_sub_agent(agent)`：返回带埋点的代理。
- `instrument_pipeline(pipeline, scenario, user_id, task_id)`：跑 pipeline 一次并产出 e2e event。

埋点内容（对应 spec `agent-evaluation`）：
- 每条 StepEvent：step_id, trace_id, kind, name, status, started/ended_at, duration_ms,
  retry_count, tokens_in/out, error, failure_category, prompt 摘要。
- 收尾时打一条 E2EEvent：trace_id, scenario, outcome, duration_ms, skills/sub_agents 列表等。
"""
from __future__ import annotations

import hashlib
import time
from typing import Any

import tiktoken

from classmind.core_loop.modules import Context, ModuleResult
from classmind.evaluation.schema import (
    E2EEvent,
    E2EOutcome,
    FailureCategory,
    PromptSnapshot,
    StepEvent,
    StepKind,
    StepStatus,
)
from classmind.evaluation.sink import InMemoryEventSink, classify_error, get_sink, now_ts


def _hash_prompt(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _prompt_snapshot(prompt: str, template: str = "", tokens: int = 0) -> PromptSnapshot:
    return PromptSnapshot(
        hash=_hash_prompt(prompt),
        template=template[:120],
        excerpt=prompt[:256],
        input_tokens=tokens,
    )


def instrument_sub_agent(agent: Any, sink: InMemoryEventSink | None = None) -> Any:
    """返回带埋点的 Sub Agent（同名 run 方法代理）。"""
    sink = sink or get_sink()

    class _Instrumented:
        name = getattr(agent, "name", agent.__class__.__name__)

        def __init__(self) -> None:
            self._inner = agent

        async def run(self, ctx: Context) -> ModuleResult:
            step = StepEvent(
                trace_id=ctx.trace.trace_id,
                kind=StepKind.SUB_AGENT,
                name=self.name,
                started_at=now_ts(),
            )
            try:
                result = await self._inner.run(ctx)
            except Exception as e:  # noqa: BLE001
                step.ended_at = now_ts()
                step.duration_ms = int((step.ended_at - step.started_at) * 1000)
                step.status = StepStatus.FAILURE
                step.error = repr(e)
                step.failure_category = classify_error(str(e))
                sink.emit_step(step)
                raise

            step.ended_at = now_ts()
            step.duration_ms = int((step.ended_at - step.started_at) * 1000)
            if result.success:
                step.status = StepStatus.OK
            else:
                step.status = StepStatus.FAILURE
                step.error = result.error
                step.failure_category = classify_error(result.error or "")
            sink.emit_step(step)
            return result

    return _Instrumented()


async def run_with_evaluation(
    pipeline: Any,
    user_input: str,
    scenario: str,
    user_id: str | None = None,
    task_id: str | None = None,
    sink: InMemoryEventSink | None = None,
) -> dict:
    """跑一次 pipeline，自动打 e2e event + 子 step events。"""
    sink = sink or get_sink()
    from classmind.core_loop.modules import Context, Trace

    trace = Trace(
        trace_id=f"trace-{int(now_ts() * 1000)}",
        scenario=scenario,
        user_id=user_id,
        started_at=now_ts(),
    )
    ctx = Context(
        user_input=user_input,
        scenario=scenario,
        trace=trace,
        user_id=user_id,
    )
    e2e = E2EEvent(
        trace_id=trace.trace_id,
        task_id=task_id or trace.trace_id,
        scenario=scenario,
        user_id=user_id,
        started_at=trace.started_at,
    )

    try:
        result = await pipeline.run(ctx)
    except Exception as e:  # noqa: BLE001
        e2e.ended_at = now_ts()
        e2e.duration_ms = int((e2e.ended_at - e2e.started_at) * 1000)
        e2e.outcome = E2EOutcome.FAILURE
        e2e.error = repr(e)
        e2e.failure_category = classify_error(str(e))
        sink.emit_e2e(e2e)
        raise

    e2e.ended_at = now_ts()
    e2e.duration_ms = int((e2e.ended_at - e2e.started_at) * 1000)
    e2e.outcome = E2EOutcome.SUCCESS if getattr(result, "success", True) else E2EOutcome.FAILURE
    e2e.error = getattr(result, "error", None) if not e2e.outcome == E2EOutcome.SUCCESS else None
    e2e.failure_category = classify_error(e2e.error or "")
    e2e.sub_agents_used = [s.name for s in sink.steps if s.trace_id == trace.trace_id]
    e2e.step_count = sum(1 for s in sink.steps if s.trace_id == trace.trace_id)
    sink.emit_e2e(e2e)
    return {"trace_id": trace.trace_id, "result": result, "e2e": e2e}


# ---------------------------------------------------------------------------
# Token 计数（库使用约定 5：token 计数走 tiktoken）
# ---------------------------------------------------------------------------

# 缓存编码器
_encoders: dict[str, tiktoken.Encoding] = {}


def _get_encoder(model: str = "gpt-4o") -> tiktoken.Encoding:
    """获取 tiktoken 编码器，带缓存。"""
    if model not in _encoders:
        try:
            _encoders[model] = tiktoken.encoding_for_model(model)
        except KeyError:
            # fallback to cl100k_base
            _encoders[model] = tiktoken.get_encoding("cl100k_base")
    return _encoders[model]


def count_tokens(text: str, model: str = "gpt-4o") -> int:
    """统计文本的 token 数量。"""
    if not text:
        return 0
    enc = _get_encoder(model)
    return len(enc.encode(text))


def count_tokens_in_messages(messages: list[dict], model: str = "gpt-4o") -> int:
    """统计消息列表的 token 数量。"""
    total = 0
    for msg in messages:
        # 每条消息额外 4 token overhead
        total += 4
        for key in ("role", "content", "name"):
            if key in msg and msg[key]:
                total += count_tokens(str(msg[key]), model)
    return total
