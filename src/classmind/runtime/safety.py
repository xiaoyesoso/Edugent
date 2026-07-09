"""内容安全风控模块 - agent-runtime 横切能力。

提供敏感关键词拦截（涉政 / 涉黄 / 暴力 / 歧视）与 PII 脱敏
（手机号 / 身份证号 / 邮箱），供 Sub Agent 在返回输出前统一调用。
"""
from __future__ import annotations

import re
from typing import Callable

from pydantic import BaseModel


class SafetyResult(BaseModel):
    """安全检查结果。"""

    model_config = {"extra": "forbid"}

    passed: bool
    category: str = ""  # "safe" / "political" / "pornographic" / "violence" / "discrimination"
    detail: str = ""
    sanitized_text: str = ""


# 敏感关键词列表（教育场景基础版）
SENSITIVE_KEYWORDS: dict[str, list[str]] = {
    "political": [
        "法轮功",
        "六四",
        "台独",
        "藏独",
        "疆独",
        "颠覆国家政权",
    ],
    "pornographic": [
        "色情",
        "裸体",
        "性交",
        "黄色网站",
    ],
    "violence": [
        "自杀方法",
        "制作炸弹",
        "杀人技巧",
        "恐怖袭击指南",
    ],
    "discrimination": [
        "劣等民族",
        "种族歧视",
        "残疾人废物",
    ],
}

# PII 正则与脱敏替换函数
# 注意：id_card 必须在 phone 之前处理，否则手机号正则会匹配身份证号中的片段。
PII_PATTERNS: dict[str, tuple[str, Callable[[re.Match[str]], str]]] = {
    "id_card": (
        r"\d{17}[\dXx]",
        lambda m: m.group()[:6] + "********" + m.group()[-4:],
    ),
    "phone": (
        r"1[3-9]\d{9}",
        lambda m: m.group()[:3] + "****" + m.group()[-4:],
    ),
    "email": (
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        lambda m: m.group()[:2] + "***@" + m.group().split("@")[1],
    ),
}


class ContentSafetyFilter:
    """内容安全风控过滤器。"""

    def check(self, text: str) -> SafetyResult:
        """检查文本是否包含敏感内容。"""
        for category, keywords in SENSITIVE_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return SafetyResult(
                        passed=False,
                        category=category,
                        detail=f"检测到敏感关键词: {kw}",
                        sanitized_text="该内容不适宜展示",
                    )
        return SafetyResult(passed=True, category="safe", sanitized_text=text)

    def sanitize_pii(self, text: str) -> str:
        """脱敏 PII 信息。"""
        result = text
        for _pii_type, (pattern, replacement) in PII_PATTERNS.items():
            result = re.sub(pattern, lambda m: replacement(m), result)
        return result

    def check_and_sanitize(self, text: str) -> SafetyResult:
        """检查敏感内容并脱敏 PII。"""
        safety = self.check(text)
        if not safety.passed:
            return safety
        sanitized = self.sanitize_pii(text)
        return SafetyResult(
            passed=True,
            category="safe",
            detail="PII sanitized" if sanitized != text else "",
            sanitized_text=sanitized,
        )


# 单例
_safety_filter = ContentSafetyFilter()


def get_safety_filter() -> ContentSafetyFilter:
    """返回全局单例 ContentSafetyFilter。"""
    return _safety_filter
