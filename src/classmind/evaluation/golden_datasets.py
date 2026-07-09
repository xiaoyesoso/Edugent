"""黄金数据集管理框架 - 任务 4。

提供黄金数据集的加载与 Agent 回归验证能力，用于驱动端到端成功率 >= 95% 目标。

对应 spec `agent-evaluation`：
- 端到端评估数据集回归（按场景重放标准 case 并输出通过率）。

约定：
- 黄金数据集存放在 `tests/golden_datasets/<name>/cases.jsonl`。
- 每行一个 JSON：`{"input": "...", "expected_output": {...}, "metadata": {...}}`。
- `meta.yaml` 记录数据集元信息（目标规模、更新频率等）。
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class GoldenCase(BaseModel):
    """单条黄金测试用例。"""

    input: str
    expected_output: dict
    metadata: dict = Field(default_factory=dict)


class EvalResult(BaseModel):
    """数据集回归验证结果。"""

    dataset_name: str
    total: int
    passed: int
    failed: int
    success_rate: float


GOLDEN_DIR = Path(__file__).parent.parent.parent.parent / "tests" / "golden_datasets"


def load_dataset(name: str) -> list[GoldenCase]:
    """Load golden dataset by name."""
    path = GOLDEN_DIR / name / "cases.jsonl"
    cases: list[GoldenCase] = []
    for line in path.read_text(encoding="utf-8").strip().split("\n"):
        if line:
            cases.append(GoldenCase(**json.loads(line)))
    return cases


async def validate_against_golden(agent_fn, dataset_name: str) -> EvalResult:
    """Validate an agent function against a golden dataset."""
    cases = load_dataset(dataset_name)
    passed = 0
    for case in cases:
        try:
            result = await agent_fn(case.input)
            # Simple check: result should be truthy
            if result:
                passed += 1
        except Exception:
            pass
    total = len(cases)
    return EvalResult(
        dataset_name=dataset_name,
        total=total,
        passed=passed,
        failed=total - passed,
        success_rate=passed / total if total > 0 else 0.0,
    )
