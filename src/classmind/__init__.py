"""ClassMind - 教育场景垂类 Agent 能力平台（OpenSpec 阶段一最小切片）。

按 openspec/changes/classmind/ 落地任务 1.1~1.4：
- 1.1 能力地图 → docs/capability_map.md
- 1.2 模块抽象 → classmind.core_loop.modules
- 1.3 编排形式 → classmind.core_loop.pipeline
- 1.4 自学 App demo → classmind.demo.self_study + examples/run_self_study_demo.py
"""
from classmind.core_loop.modules import (
    Context,
    DecisionModule,
    EvaluationModule,
    MemoryModule,
    Module,
    ModuleResult,
    PlanningModule,
    ToolCallModule,
    default_modules,
    run_module,
)
from classmind.core_loop.orchestrator import Orchestrator
from classmind.core_loop.pipeline import (
    Fallback,
    Loop,
    Parallel,
    Sequential,
    make_self_study_pipeline,
)
from classmind.evaluation.tracer import (
    StepRecord,
    Trace,
    TraceRecorder,
    evaluate_end_to_end,
)
from classmind.runtime.llm import (
    create_chat_model,
    get_default_model_name,
)

__all__ = [
    "Context",
    "DecisionModule",
    "EvaluationModule",
    "Fallback",
    "Loop",
    "MemoryModule",
    "Module",
    "ModuleResult",
    "Orchestrator",
    "Parallel",
    "PlanningModule",
    "Sequential",
    "StepRecord",
    "ToolCallModule",
    "Trace",
    "TraceRecorder",
    "create_chat_model",
    "default_modules",
    "evaluate_end_to_end",
    "get_default_model_name",
    "make_self_study_pipeline",
    "run_module",
]

__version__ = "0.1.0"
