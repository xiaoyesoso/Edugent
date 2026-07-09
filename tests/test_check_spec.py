"""Spec 评审 Checklist 脚本测试（PRD §9.4）。

用一个完整 spec + 一个缺字段 spec 验证 run_checks 输出。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# 把 scripts/ 加入 sys.path 以导入 check_spec
_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from check_spec import run_checks  # noqa: E402


# ---------------------------------------------------------------------------
# 测试数据
# ---------------------------------------------------------------------------

COMPLETE_SPEC = """\
# Agent Spec: 推题 Agent

## Agent ID
agent://edu/push-question

## 功能描述
基于学生当前知识点推荐练习题。

## 输入 Schema
```json
{"user_id": "string", "knowledge_point_id": "string"}
```

## 输出 Schema
```json
{"questions": "list"}
```

## 触发条件
学生完成章节学习后自动触发。

## 执行步骤
1. 查询知识点
2. 检索题目

## 成功标准
- 推荐题目与知识点一致率 >= 98%。
- 题目难度符合目标难度率 >= 90%。

## 失败处理
重试 3 次后降级为热门题目推荐，并发送告警。

## 安全约束
题目内容需通过适龄性审核与客观性校验。

## 性能约束
响应时间 < 2000ms，Token 消耗 < 4096。

## 测试用例
- TC-001: 正常推题流程
- TC-002: 知识点不存在时降级
"""

INCOMPLETE_SPEC = """\
# Agent Spec: 诊断 Agent

## Agent ID
agent://edu/diagnosis

## 功能描述
对学生知识点掌握情况进行诊断。

## 触发条件
学生请求诊断。

## 成功标准
诊断结果准确。
"""

EXPECTED_CHECK_NAMES = [
    "schema_completeness",
    "trigger_clarity",
    "success_quantifiable",
    "failure_handling",
    "safety_constraints",
    "performance_constraints",
    "test_cases",
]


# ---------------------------------------------------------------------------
# 测试
# ---------------------------------------------------------------------------

class TestRunChecksComplete:
    def test_complete_spec_passes_all(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        assert result["passed"] is True
        assert len(result["checks"]) == 7

    def test_check_names_match_prd(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        names = [c["name"] for c in result["checks"]]
        assert names == EXPECTED_CHECK_NAMES

    def test_all_checks_pass(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        for chk in result["checks"]:
            assert chk["passed"] is True, f"{chk['name']} 应通过: {chk['detail']}"

    def test_schema_completeness_detail(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        schema_check = next(c for c in result["checks"] if c["name"] == "schema_completeness")
        assert schema_check["passed"] is True

    def test_success_quantifiable_detects_percentage(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        success_check = next(c for c in result["checks"] if c["name"] == "success_quantifiable")
        assert success_check["passed"] is True


class TestRunChecksIncomplete:
    def test_incomplete_spec_fails(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        assert result["passed"] is False

    def test_missing_schema_detected(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        schema_check = next(c for c in result["checks"] if c["name"] == "schema_completeness")
        assert schema_check["passed"] is False
        assert "输出 Schema" in schema_check["detail"]

    def test_success_not_quantifiable(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        success_check = next(c for c in result["checks"] if c["name"] == "success_quantifiable")
        assert success_check["passed"] is False

    def test_missing_failure_handling(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        failure_check = next(c for c in result["checks"] if c["name"] == "failure_handling")
        assert failure_check["passed"] is False

    def test_missing_safety(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        safety_check = next(c for c in result["checks"] if c["name"] == "safety_constraints")
        assert safety_check["passed"] is False

    def test_missing_performance(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        perf_check = next(c for c in result["checks"] if c["name"] == "performance_constraints")
        assert perf_check["passed"] is False

    def test_missing_test_cases(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        test_check = next(c for c in result["checks"] if c["name"] == "test_cases")
        assert test_check["passed"] is False

    def test_trigger_present(self) -> None:
        result = run_checks(INCOMPLETE_SPEC)
        trigger_check = next(c for c in result["checks"] if c["name"] == "trigger_clarity")
        assert trigger_check["passed"] is True


class TestRunChecksEdgeCases:
    def test_empty_content(self) -> None:
        result = run_checks("")
        assert result["passed"] is False
        assert len(result["checks"]) == 7
        for chk in result["checks"]:
            assert chk["passed"] is False

    def test_english_headers(self) -> None:
        english_spec = """\
# Tool Spec

## Input Schema
{"query": "string"}

## Output Schema
{"result": "string"}

## Trigger
User submits query.

## Success Criteria
Accuracy >= 95%.

## Failure Handling
Retry 3 times then fallback.

## Safety
Content must pass safety audit.

## Performance
Latency < 500ms.

## Test Cases
- TC-001: normal flow
"""
        result = run_checks(english_spec)
        assert result["passed"] is True

    def test_output_structure(self) -> None:
        result = run_checks(COMPLETE_SPEC)
        assert "passed" in result
        assert "checks" in result
        assert isinstance(result["passed"], bool)
        assert isinstance(result["checks"], list)
        for chk in result["checks"]:
            assert set(chk.keys()) == {"name", "passed", "detail"}
            assert isinstance(chk["name"], str)
            assert isinstance(chk["passed"], bool)
            assert isinstance(chk["detail"], str)
