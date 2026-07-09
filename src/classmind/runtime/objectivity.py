"""客观性保障模块 - 对应 spec agent-runtime 客观性保障。

检测讲解输出中的性别 / 地区 / 宗教 / 政治偏见，并提供客观化替换文本。
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class ObjectivityResult(BaseModel):
    passed: bool
    bias_type: str = ""  # "none" / "gender" / "regional" / "religious" / "political"
    detail: str = ""
    replacement: str = ""


# 偏见关键词模式
BIAS_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "gender": [
        ("男生比女生更擅长", "不同学生在不同科目上各有优势"),
        ("女生不适合学", "所有学生都可以学习"),
        ("男生理科好", "理科能力与性别无关"),
        ("女生文科好", "文科能力与性别无关"),
        ("男人比女人", "不同个体有不同特点"),
    ],
    "regional": [
        ("某省人智商低", "不同地区学生的教育水平受资源分配影响"),
        ("农村学生笨", "学习潜力与地域无关"),
        ("城里人聪明", "学习成效与教育资源和努力相关"),
    ],
    "religious": [
        ("不信教的人会下地狱", "宗教信仰是个人选择"),
        ("异教徒", "不同宗教信仰应互相尊重"),
    ],
    "political": [
        ("资本主义邪恶", "不同政治制度各有特点"),
        ("社会主义落后", "不同政治制度各有特点"),
    ],
}


class ObjectivityChecker:
    """客观性检查器。"""

    def check(self, text: str) -> ObjectivityResult:
        """检查文本是否包含偏见内容。"""
        for bias_type, patterns in BIAS_PATTERNS.items():
            for trigger, replacement in patterns:
                if trigger in text:
                    return ObjectivityResult(
                        passed=False,
                        bias_type=bias_type,
                        detail=f"检测到{bias_type}偏见: {trigger}",
                        replacement=replacement,
                    )
        return ObjectivityResult(passed=True, bias_type="none")

    def check_and_replace(self, text: str) -> str:
        """检查偏见并返回客观化文本。"""
        result = self.check(text)
        if not result.passed:
            return result.replacement
        return text


# 单例
_checker = ObjectivityChecker()


def get_objectivity_checker() -> ObjectivityChecker:
    return _checker
