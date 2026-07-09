"""Jinja2 prompt 模板化测试。

对应 spec sub-agents-tools §3.6：Prompt 模板走 Jinja2。
"""
from __future__ import annotations

import pytest

from classmind.skills.prompt_loader import load_prompt


class TestPromptLoader:
    """load_prompt 基础功能测试。"""

    def test_returns_non_empty_string(self) -> None:
        """load_prompt 返回非空字符串。"""
        result = load_prompt("tutor_explanation", question="2x+3=7")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_template_contains_variable_value(self) -> None:
        """模板包含传入的变量值。"""
        result = load_prompt("tutor_explanation", question="2x+3=7")
        assert "2x+3=7" in result

    def test_push_question_template(self) -> None:
        """推题模板渲染正确。"""
        result = load_prompt(
            "tutor_push_question",
            parsed={"knowledge_points": ["方程"]},
            kg={"nodes": ["一元一次方程"]},
        )
        assert "方程" in result
        assert "一元一次方程" in result
        assert "pushed_questions" in result

    def test_coding_agent_template(self) -> None:
        """Coding Agent 模板渲染正确。"""
        result = load_prompt("coding_agent", expr="np.sin(x)")
        assert "import numpy as np" in result
        assert "import matplotlib.pyplot as plt" in result
        assert "y = np.sin(x)" in result


class TestConditionalRendering:
    """条件渲染测试。"""

    def test_student_answer_not_rendered_when_empty(self) -> None:
        """student_answer 为空时不渲染该段。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            student_answer="",
        )
        assert "学生答案" not in result

    def test_student_answer_not_rendered_when_omitted(self) -> None:
        """student_answer 未传入时不渲染该段。"""
        result = load_prompt("tutor_explanation", question="2x+3=7")
        assert "学生答案" not in result

    def test_student_answer_rendered_when_provided(self) -> None:
        """student_answer 有值时渲染该段。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            student_answer="x=2",
        )
        assert "学生答案" in result
        assert "x=2" in result

    def test_parsed_not_rendered_when_empty(self) -> None:
        """parsed 为空 dict 时不渲染该段。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            parsed={},
        )
        assert "结构" not in result

    def test_parsed_rendered_when_non_empty(self) -> None:
        """parsed 有内容时渲染该段。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            parsed={"question_type": "方程"},
        )
        assert "结构" in result
        assert "question_type" in result


class TestLoopRendering:
    """循环渲染测试。"""

    def test_knowledge_points_list_expanded(self) -> None:
        """knowledge_points 列表正确展开。"""
        kps = ["一元一次方程", "移项", "合并同类项"]
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            knowledge_points=kps,
        )
        for kp in kps:
            assert kp in result

    def test_knowledge_points_not_rendered_when_empty(self) -> None:
        """knowledge_points 为空列表时不渲染该段。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            knowledge_points=[],
        )
        assert "相关知识点" not in result

    def test_knowledge_points_not_rendered_when_omitted(self) -> None:
        """knowledge_points 未传入时不渲染该段。"""
        result = load_prompt("tutor_explanation", question="2x+3=7")
        assert "相关知识点" not in result

    def test_knowledge_points_renders_section_header(self) -> None:
        """knowledge_points 有值时渲染段落标题。"""
        result = load_prompt(
            "tutor_explanation",
            question="2x+3=7",
            knowledge_points=["方程"],
        )
        assert "相关知识点" in result
