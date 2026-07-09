"""黄金数据集管理框架测试 - 任务 4。"""
from __future__ import annotations

import pytest

from classmind.evaluation.golden_datasets import (
    EvalResult,
    GoldenCase,
    load_dataset,
    validate_against_golden,
)

ALL_DATASETS = ["self_study", "lesson_plan", "push_question", "explanation", "safety"]


def test_load_self_study_non_empty() -> None:
    cases = load_dataset("self_study")
    assert isinstance(cases, list)
    assert len(cases) > 0
    assert all(isinstance(c, GoldenCase) for c in cases)


def test_load_push_question_has_10_cases() -> None:
    cases = load_dataset("push_question")
    assert len(cases) == 10


@pytest.mark.parametrize("dataset_name", ALL_DATASETS)
def test_all_datasets_loadable(dataset_name: str) -> None:
    cases = load_dataset(dataset_name)
    assert len(cases) == 10
    for case in cases:
        assert case.input
        assert isinstance(case.expected_output, dict)
        assert "difficulty" in case.metadata
        assert "subject" in case.metadata


async def test_validate_against_golden_with_mock_agent() -> None:
    async def mock_agent_fn(user_input: str) -> str:
        return f"mock answer for: {user_input}"

    result = await validate_against_golden(mock_agent_fn, "self_study")
    assert isinstance(result, EvalResult)
    assert result.dataset_name == "self_study"
    assert result.total == 10
    assert result.passed == 10
    assert result.failed == 0
    assert result.success_rate == 1.0


async def test_validate_against_golden_with_failing_agent() -> None:
    async def failing_agent_fn(user_input: str) -> str:
        return ""

    result = await validate_against_golden(failing_agent_fn, "lesson_plan")
    assert result.total == 10
    assert result.passed == 0
    assert result.failed == 10
    assert result.success_rate == 0.0


async def test_validate_against_golden_with_exception_agent() -> None:
    async def exception_agent_fn(user_input: str) -> str:
        raise RuntimeError("boom")

    result = await validate_against_golden(exception_agent_fn, "safety")
    assert result.total == 10
    assert result.passed == 0
    assert result.failed == 10
    assert result.success_rate == 0.0
