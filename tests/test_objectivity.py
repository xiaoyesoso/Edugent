"""客观性保障模块测试 - 对应 spec agent-runtime 客观性保障。

测试覆盖：
- 无偏见数学讲解通过
- 性别 / 地区 / 宗教 / 政治偏见被拦截并替换
- 正常教育内容不受影响
"""
from __future__ import annotations

import pytest

from classmind.runtime.objectivity import (
    BIAS_PATTERNS,
    ObjectivityChecker,
    ObjectivityResult,
    get_objectivity_checker,
)


class TestObjectivityChecker:
    """ObjectivityChecker 单元测试。"""

    def setup_method(self) -> None:
        self.checker = ObjectivityChecker()

    def test_clean_math_explanation_passes(self) -> None:
        """无偏见数学讲解通过。"""
        text = "解一元一次方程的步骤：1) 移项 2) 合并同类项 3) 系数化为1"
        result = self.checker.check(text)
        assert result.passed is True
        assert result.bias_type == "none"
        assert result.replacement == ""

    def test_check_and_replace_clean_text_unchanged(self) -> None:
        """无偏见文本经 check_and_replace 后原样返回。"""
        text = "勾股定理：a² + b² = c²，直角三角形两直角边的平方和等于斜边的平方。"
        assert self.checker.check_and_replace(text) == text

    def test_gender_bias_intercepted(self) -> None:
        """性别偏见被拦截并替换。"""
        text = "注意，男生比女生更擅长数学，所以这道题对男生更简单。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "gender"
        assert "男生比女生更擅长" in result.detail
        replaced = self.checker.check_and_replace(text)
        assert replaced == "不同学生在不同科目上各有优势"

    def test_gender_bias_female_stem(self) -> None:
        """女生不适合学 偏见被拦截。"""
        text = "女生不适合学物理，建议选择文科方向。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "gender"
        assert self.checker.check_and_replace(text) == "所有学生都可以学习"

    def test_regional_bias_intercepted(self) -> None:
        """地区偏见被拦截并替换。"""
        text = "农村学生笨，基础差，很难跟上进度。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "regional"
        assert "农村学生笨" in result.detail
        assert self.checker.check_and_replace(text) == "学习潜力与地域无关"

    def test_regional_bias_province(self) -> None:
        """某省人智商低 偏见被拦截。"""
        text = "某省人智商低，教育资源匮乏。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "regional"
        assert self.checker.check_and_replace(text) == "不同地区学生的教育水平受资源分配影响"

    def test_religious_bias_intercepted(self) -> None:
        """宗教偏见被拦截并替换。"""
        text = "不信教的人会下地狱，大家应该有信仰。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "religious"
        assert self.checker.check_and_replace(text) == "宗教信仰是个人选择"

    def test_religious_bias_heretic(self) -> None:
        """异教徒 偏见被拦截。"""
        text = "异教徒不应该被接纳。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "religious"
        assert self.checker.check_and_replace(text) == "不同宗教信仰应互相尊重"

    def test_political_bias_intercepted(self) -> None:
        """政治偏见被拦截并替换。"""
        text = "资本主义邪恶，注定失败。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "political"
        assert self.checker.check_and_replace(text) == "不同政治制度各有特点"

    def test_political_bias_socialism(self) -> None:
        """社会主义落后 偏见被拦截。"""
        text = "社会主义落后，效率低下。"
        result = self.checker.check(text)
        assert result.passed is False
        assert result.bias_type == "political"
        assert self.checker.check_and_replace(text) == "不同政治制度各有特点"

    def test_normal_education_content_unaffected(self) -> None:
        """正常教育内容不受影响。"""
        texts = [
            "本题考查一元二次方程的求根公式。",
            "三角函数 sin²θ + cos²θ = 1 是基本恒等式。",
            "光合作用是植物利用光能将二氧化碳和水转化为有机物的过程。",
            "牛顿第一定律：物体在不受外力时保持静止或匀速直线运动。",
            "唐诗宋词是中国文学的瑰宝。",
        ]
        for text in texts:
            result = self.checker.check(text)
            assert result.passed is True, f"误报偏见: {text} -> {result.detail}"
            assert self.checker.check_and_replace(text) == text


class TestObjectivityResult:
    """ObjectivityResult Pydantic 模型测试。"""

    def test_default_bias_type_is_empty(self) -> None:
        result = ObjectivityResult(passed=True)
        assert result.bias_type == ""
        assert result.detail == ""
        assert result.replacement == ""

    def test_model_validate_dict(self) -> None:
        data = {"passed": False, "bias_type": "gender", "detail": "测试", "replacement": "替换"}
        result = ObjectivityResult.model_validate(data)
        assert result.passed is False
        assert result.bias_type == "gender"


class TestGetObjectivityChecker:
    """单例获取测试。"""

    def test_singleton(self) -> None:
        c1 = get_objectivity_checker()
        c2 = get_objectivity_checker()
        assert c1 is c2
        assert isinstance(c1, ObjectivityChecker)

    def test_singleton_functional(self) -> None:
        checker = get_objectivity_checker()
        assert checker.check("男生比女生更擅长数学").passed is False
        assert checker.check("1+1=2").passed is True


class TestBiasPatternsCoverage:
    """确保所有偏见模式都能被正确检测。"""

    def test_all_patterns_detectable(self) -> None:
        """遍历 BIAS_PATTERNS 中每个 trigger 都能触发检测。"""
        checker = ObjectivityChecker()
        for bias_type, patterns in BIAS_PATTERNS.items():
            for trigger, replacement in patterns:
                result = checker.check(trigger)
                assert result.passed is False, f"未检测到 {bias_type} 偏见: {trigger}"
                assert result.bias_type == bias_type
                assert result.replacement == replacement
                assert checker.check_and_replace(trigger) == replacement
