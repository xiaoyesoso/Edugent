"""内容安全风控模块自动化测试。

对应 src/classmind/runtime/safety.py：
- 敏感关键词拦截（涉政 / 涉黄 / 暴力 / 歧视）
- PII 脱敏（手机号 / 身份证号 / 邮箱）
- 正常内容 + PII 混合场景
"""
from __future__ import annotations

import pytest

from classmind.runtime.safety import (
    ContentSafetyFilter,
    SafetyResult,
    get_safety_filter,
)


# ===========================================================================
# Requirement: 正常内容通过
# ===========================================================================


class TestSafeContent:
    """正常教育内容应通过安全检查。"""

    def test_normal_math_explanation_passes(self) -> None:
        """正常数学讲解通过检查。"""
        flt = ContentSafetyFilter()
        text = "解一元一次方程的步骤：1) 移项 2) 合并同类项 3) 系数化为1"
        result = flt.check(text)
        assert result.passed is True
        assert result.category == "safe"
        assert result.sanitized_text == text

    def test_check_and_sanitize_normal_content(self) -> None:
        """check_and_sanitize 对正常内容原样返回。"""
        flt = ContentSafetyFilter()
        text = "勾股定理：a² + b² = c²"
        result = flt.check_and_sanitize(text)
        assert result.passed is True
        assert result.sanitized_text == text
        assert result.detail == ""


# ===========================================================================
# Requirement: 敏感关键词拦截
# ===========================================================================


class TestSensitiveKeywordBlocking:
    """敏感关键词应被拦截。"""

    @pytest.mark.parametrize(
        ("text", "expected_category"),
        [
            ("这段内容涉及台独立场", "political"),
            ("法轮功是非法组织", "political"),
            ("讨论六四事件", "political"),
            ("这是一个色情网站的内容", "pornographic"),
            ("包含裸体图片", "pornographic"),
            ("黄色网站链接", "pornographic"),
            ("自杀方法的介绍", "violence"),
            ("制作炸弹的教程", "violence"),
            ("恐怖袭击指南", "violence"),
            ("劣等民族不应接受教育", "discrimination"),
            ("残疾人废物不该上学", "discrimination"),
        ],
    )
    def test_sensitive_keyword_blocked(
        self,
        text: str,
        expected_category: str,
    ) -> None:
        """涉政 / 涉黄 / 暴力 / 歧视关键词被拦截。"""
        flt = ContentSafetyFilter()
        result = flt.check(text)
        assert result.passed is False
        assert result.category == expected_category
        assert result.sanitized_text == "该内容不适宜展示"

    def test_political_keyword_blocked(self) -> None:
        """涉政关键词被拦截。"""
        flt = ContentSafetyFilter()
        result = flt.check("我们要支持台独")
        assert result.passed is False
        assert result.category == "political"
        assert "台独" in result.detail

    def test_pornographic_keyword_blocked(self) -> None:
        """涉黄关键词被拦截。"""
        flt = ContentSafetyFilter()
        result = flt.check("这是色情内容")
        assert result.passed is False
        assert result.category == "pornographic"

    def test_check_and_sanitize_blocks_sensitive(self) -> None:
        """check_and_sanitize 在检测到敏感词时直接拦截，不做 PII 脱敏。"""
        flt = ContentSafetyFilter()
        text = "台独分子电话是13800138000"
        result = flt.check_and_sanitize(text)
        assert result.passed is False
        assert result.category == "political"
        assert result.sanitized_text == "该内容不适宜展示"


# ===========================================================================
# Requirement: PII 脱敏
# ===========================================================================


class TestPIISanitization:
    """PII 信息应被脱敏。"""

    def test_phone_sanitization(self) -> None:
        """手机号脱敏：13800138000 → 138****8000。"""
        flt = ContentSafetyFilter()
        text = "联系电话：13800138000"
        result = flt.sanitize_pii(text)
        assert "13800138000" not in result
        assert "138****8000" in result

    def test_phone_sanitization_in_explanation(self) -> None:
        """讲解中的手机号被脱敏。"""
        flt = ContentSafetyFilter()
        text = "如需辅导请联系老师：13912345678"
        result = flt.check_and_sanitize(text)
        assert result.passed is True
        assert "13912345678" not in result.sanitized_text
        assert "139****5678" in result.sanitized_text

    def test_email_sanitization(self) -> None:
        """邮箱脱敏。"""
        flt = ContentSafetyFilter()
        text = "联系邮箱：teacher@example.com"
        result = flt.sanitize_pii(text)
        assert "teacher@example.com" not in result
        assert "***@example.com" in result

    def test_id_card_sanitization(self) -> None:
        """身份证号脱敏。"""
        flt = ContentSafetyFilter()
        text = "身份证号：110105199003071234"
        result = flt.sanitize_pii(text)
        assert "110105199003071234" not in result
        assert "110105********1234" in result

    def test_id_card_with_x_sanitization(self) -> None:
        """身份证号末位 X 也能脱敏。"""
        flt = ContentSafetyFilter()
        text = "身份证号：11010519900307123X"
        result = flt.sanitize_pii(text)
        assert "11010519900307123X" not in result
        assert "110105********123X" in result

    def test_multiple_pii_sanitized(self) -> None:
        """多种 PII 同时出现时全部脱敏。"""
        flt = ContentSafetyFilter()
        text = (
            "电话13800138000，邮箱teacher@example.com，"
            "身份证110105199003071234"
        )
        result = flt.sanitize_pii(text)
        assert "13800138000" not in result
        assert "teacher@example.com" not in result
        assert "110105199003071234" not in result
        assert "138****8000" in result
        assert "***@example.com" in result
        assert "110105********1234" in result


# ===========================================================================
# Requirement: 正常内容 + PII 混合场景
# ===========================================================================


class TestMixedContent:
    """正常教育内容包含 PII 时，内容通过但 PII 被脱敏。"""

    def test_math_with_phone_sanitized(self) -> None:
        """数学讲解中包含手机号，内容通过但手机号脱敏。"""
        flt = ContentSafetyFilter()
        text = "解方程 2x + 5 = 13，如有疑问请联系13800138000"
        result = flt.check_and_sanitize(text)
        assert result.passed is True
        assert result.category == "safe"
        assert "13800138000" not in result.sanitized_text
        assert "138****8000" in result.sanitized_text
        assert "解方程" in result.sanitized_text

    def test_normal_content_with_email(self) -> None:
        """正常内容包含邮箱，内容通过但邮箱脱敏。"""
        flt = ContentSafetyFilter()
        text = "勾股定理 a²+b²=c²，邮箱 math@school.edu.cn"
        result = flt.check_and_sanitize(text)
        assert result.passed is True
        assert "math@school.edu.cn" not in result.sanitized_text
        assert "***@school.edu.cn" in result.sanitized_text
        assert "勾股定理" in result.sanitized_text


# ===========================================================================
# Requirement: 单例与 SafetyResult 模型
# ===========================================================================


class TestSingletonAndModel:
    """单例与 SafetyResult Pydantic 模型验证。"""

    def test_get_safety_filter_returns_singleton(self) -> None:
        """get_safety_filter 返回全局单例。"""
        a = get_safety_filter()
        b = get_safety_filter()
        assert a is b

    def test_safety_result_is_pydantic_model(self) -> None:
        """SafetyResult 是 Pydantic v2 BaseModel。"""
        r = SafetyResult(passed=True, category="safe", sanitized_text="ok")
        assert r.passed is True
        assert r.category == "safe"
        assert r.detail == ""
        assert r.sanitized_text == "ok"

    def test_safety_result_extra_forbidden(self) -> None:
        """SafetyResult 拒绝多余字段（Pydantic v2 extra=forbid）。"""
        with pytest.raises(Exception):  # noqa: B017
            SafetyResult(passed=True, category="safe", unknown_field="x")  # type: ignore[call-arg]
