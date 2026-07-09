"""SkillRegistry — 统一注册 / 调用 / 监控入口（spec §3.6）。

- 注册：register(name, module, input_schema, output_schema, constraints, monitoring)
       -> 返回 `SkillDescription`，并缓存到内部索引。
- 调用：invoke(name, ctx, payload=None, recorder=None)
       -> 校验输入 → 调 invoker → 校验输出（若 invoker 返回 mapping）→ 监控埋点
- 监控：默认会试图通过 `ctx.shared_state` 找到 `trace` / `recorder` 写入 step 事件；
       也可以显式传 `recorder`。
- 限流：支持 `constraints.qps`（占位实现：用 in-memory token bucket，3.10 落地）。
"""
from __future__ import annotations

import inspect
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable

from classmind.skills.contract import (
    ContractError,
    validate_input,
    validate_output,
)
from classmind.skills.description import SkillDescription


@dataclass
class _TokenBucket:
    """最简 in-memory token bucket（占位）。"""

    qps: float = 0.0
    _tokens: float = 0.0
    _last: float = field(default_factory=lambda: time.time())
    _window: deque[float] = field(default_factory=deque)

    def take(self) -> bool:
        """QPS 限流：返回 True 表示放行，False 表示触发限流。"""
        if self.qps <= 0:
            return True
        now = time.time()
        # 清掉 1 秒以外的
        while self._window and now - self._window[0] > 1.0:
            self._window.popleft()
        if len(self._window) >= self.qps:
            return False
        self._window.append(now)
        return True


class SkillRegistry:
    """skill 注册表 + 统一调用 / 监控。"""

    def __init__(self) -> None:
        self._registry: dict[str, SkillDescription] = {}
        # name -> 限流桶
        self._buckets: dict[str, _TokenBucket] = {}
        # 监控埋点：name -> 累计 step 事件
        self._events: dict[str, list[dict[str, Any]]] = defaultdict(list)
        # 注入的 hook：每次 invoke 成功后会调 fn(name, latency_ms, ok)
        self._monitor_hooks: list[Callable[[str, float, bool], None]] = []

    # ------------------------------------------------------------------
    # 注册
    # ------------------------------------------------------------------
    def register(
        self,
        name: str,
        module: Any,
        input_schema: dict[str, str] | None = None,
        output_schema: dict[str, str] | None = None,
        *,
        invoker: Callable[..., Any] | None = None,
        constraints: dict[str, Any] | None = None,
        monitoring: dict[str, Any] | None = None,
    ) -> SkillDescription:
        """注册 skill，返回 `SkillDescription`。重复注册会覆盖并清掉限流桶。"""
        desc = SkillDescription(
            name=name,
            input_schema=input_schema or {},
            output_schema=output_schema or {},
            module=module,
            invoker=invoker,
            constraints=constraints or {},
            monitoring=monitoring or {},
        )
        self._registry[name] = desc
        # 重新建立限流桶
        qps = float(desc.constraints.get("qps", 0) or 0)
        self._buckets[name] = _TokenBucket(qps=qps)
        return desc

    def get(self, name: str) -> SkillDescription | None:
        return self._registry.get(name)

    def list(self) -> list[str]:
        return list(self._registry.keys())

    def add_monitor_hook(self, hook: Callable[[str, float, bool], None]) -> None:
        self._monitor_hooks.append(hook)

    # ------------------------------------------------------------------
    # 调用
    # ------------------------------------------------------------------
    def invoke(
        self,
        name: str,
        ctx: Any,
        payload: Any | None = None,
        *,
        recorder: Any | None = None,
    ) -> Any:
        """统一调用入口：
        1) 限流检查（constraints.qps）
        2) 校验 input_schema
        3) 调 invoker / module.run
        4) 校验 output_schema（若返回值是 mapping）
        5) 写监控埋点 + 调用 monitor hooks
        """
        desc = self._registry.get(name)
        if desc is None:
            raise KeyError(f"skill {name!r} not registered")

        bucket = self._buckets.get(name) or _TokenBucket(qps=0)
        if not bucket.take():
            self._record_event(
                name=name,
                ok=False,
                latency_ms=0.0,
                error_category="rate_limited",
                recorder=recorder,
                ctx=ctx,
            )
            raise PermissionError(f"skill {name!r} rate limited (qps exceeded)")

        # 输入校验
        if desc.input_schema and payload is not None:
            validate_input(desc.input_schema, payload)

        start = time.perf_counter()
        ok = False
        err_category: str | None = None
        result: Any = None
        try:
            target = desc.invoker or (desc.module.run if hasattr(desc.module, "run") else None)
            if target is None:
                raise TypeError(f"skill {name!r} has no invoker or run()")
            res = target(ctx) if payload is None else target(ctx, payload)
            if inspect.iscoroutine(res):
                # 同步上下文也能调：用一次性事件循环跑掉
                import asyncio

                try:
                    asyncio.get_running_loop()
                    # 已在事件循环中，不能同步等；通过 run_in_executor 兜底
                    import concurrent.futures

                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                        res = ex.submit(asyncio.run, res).result()
                except RuntimeError:
                    # 不在事件循环中
                    res = asyncio.run(res)
            result = res
            if desc.output_schema and isinstance(result, dict):
                validate_output(desc.output_schema, result)
            ok = True
        except ContractError as e:
            err_category = "contract_error"
            self._record_event(
                name=name,
                ok=False,
                latency_ms=(time.perf_counter() - start) * 1000,
                error_category=err_category,
                recorder=recorder,
                ctx=ctx,
                error=str(e),
            )
            raise
        except Exception as e:  # noqa: BLE001
            err_category = "invoke_error"
            self._record_event(
                name=name,
                ok=False,
                latency_ms=(time.perf_counter() - start) * 1000,
                error_category=err_category,
                recorder=recorder,
                ctx=ctx,
                error=str(e),
            )
            raise

        latency_ms = (time.perf_counter() - start) * 1000
        self._record_event(
            name=name,
            ok=ok,
            latency_ms=latency_ms,
            error_category=None,
            recorder=recorder,
            ctx=ctx,
        )
        return result

    # ------------------------------------------------------------------
    # 内部
    # ------------------------------------------------------------------
    def _record_event(
        self,
        *,
        name: str,
        ok: bool,
        latency_ms: float,
        error_category: str | None,
        recorder: Any | None,
        ctx: Any,
        error: str | None = None,
    ) -> None:
        event = {
            "name": name,
            "ok": ok,
            "latency_ms": latency_ms,
            "error_category": error_category,
            "error": error,
        }
        self._events[name].append(event)
        # 写到 ctx.shared_state 供 orchestrator 收
        if ctx is not None and hasattr(ctx, "shared_state"):
            events = ctx.shared_state.setdefault("skill_events", [])
            events.append(event)
        # 显式 recorder
        if recorder is not None and hasattr(recorder, "record_step"):
            try:
                recorder.record_step(
                    module=name,
                    success=ok,
                    latency_ms=latency_ms,
                    error=error or error_category or "",
                )
            except Exception:  # noqa: BLE001
                # 监控埋点失败不影响主流程
                pass
        # hooks
        for h in self._monitor_hooks:
            try:
                h(name, latency_ms, ok)
            except Exception:  # noqa: BLE001
                pass

    def events_for(self, name: str) -> list[dict[str, Any]]:
        return list(self._events.get(name, ()))

    def reset(self) -> None:
        self._events.clear()
        self._buckets.clear()
        for desc in self._registry.values():
            qps = float(desc.constraints.get("qps", 0) or 0)
            self._buckets[desc.name] = _TokenBucket(qps=qps)
