"""自学 App 端到端 demo 入口 - 任务 1.4 验收。

用法：
    python -m examples.run_self_study_demo                # 用 mock LLM 跑通
    DASHSCOPE_API_KEY=... python -m examples.run_self_study_demo
    OPENAI_API_KEY=... python -m examples.run_self_study_demo
    OLLAMA_HOST=http://localhost:11434 python -m examples.run_self_study_demo

按 spec 1.4：在 agentscope 2.0 上跑通 Core Loop 自学 App demo。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="ClassMind 自学 App 端到端 demo")
    parser.add_argument(
        "--question",
        default="解方程 2x + 5 = 13",
        help="学生提交的数学题",
    )
    parser.add_argument(
        "--backend",
        default=None,
        choices=["dashscope", "openai", "ollama", "mock"],
        help="强制指定 LLM 后端；缺省时按环境变量自动选择",
    )
    parser.add_argument(
        "--user-id",
        default="student_demo_001",
    )
    args = parser.parse_args()

    # 让 src/ 下的 classmind 包可被 import
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

    from classmind.demo.self_study import run_self_study  # noqa: E402
    from classmind.runtime.llm import create_chat_model, get_default_model_name  # noqa: E402

    backend = args.backend or None
    model_name = get_default_model_name() if backend is None else None
    if backend is None and model_name != "mock-llm":
        # 走环境变量决定的默认后端
        pass

    model = create_chat_model(backend=backend, model_name=model_name)
    print(f"[demo] backend={getattr(model, 'model_name', '?')}  question={args.question!r}")

    result = asyncio.run(run_self_study(args.question, model, user_id=args.user_id))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
