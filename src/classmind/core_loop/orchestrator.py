"""Orchestrator 主类 - 把 Context / Pipeline / Trace 串成一次端到端调用。

对外暴露 `Orchestrator.run(user_input, scenario, user_id)`，业务侧（自学 App / 导学案）调用同一个 API。
对应 spec Scenario「在自学 App 中编排一次解题流程」与「抽象后的模块可被导学案复用」。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from classmind.core_loop.modules import (
    Context,
    ModuleResult,
    run_module,
)
from classmind.core_loop.pipeline import Sequential
from classmind.evaluation.tracer import (
    TraceRecorder,
    evaluate_end_to_end,
)


@dataclass
class Orchestrator:
    """模块化 Orchestrator，业务侧只需注入 Pipeline。"""
    pipeline: Sequential
    scenario: str = "self_study"

    async def run(
        self,
        user_input: str,
        user_id: str | None = None,
        extra_state: dict[str, Any] | None = None,
    ) -> ModuleResult:
        recorder = TraceRecorder(scenario=self.scenario, user_id=user_id)
        trace = recorder.start_trace()
        ctx = Context(
            user_input=user_input,
            scenario=self.scenario,
            trace=trace,
            user_id=user_id,
            shared_state=extra_state or {},
        )

        try:
            result = await self.pipeline.run(ctx)
        except Exception as e:  # noqa: BLE001
            result = ModuleResult(success=False, error=repr(e))
            trace.add_step(
                __import__("classmind.evaluation.tracer", fromlist=["StepRecord"])
                .StepRecord(
                    module="orchestrator",
                    started_at=trace.started_at,
                    ended_at=__import__("time").time(),
                    success=False,
                    error=repr(e),
                )
            )

        # 阶段二会做更精确的 end-to-end 判定（任务 1.5）
        ok = result.success and evaluate_end_to_end(trace)
        trace.finalize(success=ok)
        result.data = {**result.data, "trace_id": trace.trace_id, "trace": trace}
        return result
