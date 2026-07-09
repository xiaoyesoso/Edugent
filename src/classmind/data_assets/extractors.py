"""题目结构化抽取协议 + 数学 / 物理 / 化学 / 生物实现。

- `BaseExtractor` 暴露 `extract(question, meta)` → `ExtractionResult`
- 各学科 Extractor 复用同一接口，业务方通过 `subject` 字段分发
- 不依赖具体 LLM（mock 模型用关键字匹配，真模型走 DashScope 兼容端点）

对应 spec 阶段二 2.7/2.8（数学）、阶段四 4.1/4.2/4.3（理科）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass
class ExtractionResult:
    """单题的结构化抽取结果。"""

    question_id: str
    subject: str
    knowledge_points: list[str] = field(default_factory=list)
    question_type: str = "unknown"  # 选择 / 填空 / 解答 / 实验 …
    difficulty: str = "medium"  # easy / medium / hard
    answer_structure: dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""
    extractor: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "question_id": self.question_id,
            "subject": self.subject,
            "knowledge_points": list(self.knowledge_points),
            "question_type": self.question_type,
            "difficulty": self.difficulty,
            "answer_structure": dict(self.answer_structure),
            "raw_text": self.raw_text,
            "extractor": self.extractor,
        }


class BaseExtractor:
    """所有学科抽取器的基类。

    - `name`: 学科标识（math / physics / chemistry / biology）
    - `subject`: 中文标签
    - `extract(question, meta)`: 同步返回 `ExtractionResult`
    """

    name: str = "base"
    subject: str = "通用"

    def extract(self, question: dict[str, Any], meta: dict[str, Any] | None = None) -> ExtractionResult:
        meta = meta or {}
        text = str(question.get("text") or question.get("stem") or "")
        return ExtractionResult(
            question_id=str(question.get("id") or meta.get("id") or ""),
            subject=self.name,
            knowledge_points=self._guess_knowledge_points(text, meta),
            question_type=self._guess_question_type(text),
            difficulty=self._guess_difficulty(text, meta),
            answer_structure=self._guess_answer_structure(text, meta),
            raw_text=text,
            extractor=self.name,
        )

    # ---- 子类可重写的钩子 ----
    def _guess_knowledge_points(self, text: str, meta: dict[str, Any]) -> list[str]:
        return []

    def _guess_question_type(self, text: str) -> str:
        if "选择" in text or re.search(r"[（(]\s*[A-D][）)]", text):
            return "选择"
        if "填空" in text:
            return "填空"
        if "解答" in text or "证明" in text or "求" in text[:20]:
            return "解答"
        if "实验" in text:
            return "实验"
        return "unknown"

    def _guess_difficulty(self, text: str, meta: dict[str, Any]) -> str:
        if meta.get("difficulty"):
            return str(meta["difficulty"])
        # 关键字粗估
        if any(k in text for k in ("综合", "压轴", "探究", "证明")):
            return "hard"
        if any(k in text for k in ("基础", "概念", "定义")):
            return "easy"
        return "medium"

    def _guess_answer_structure(self, text: str, meta: dict[str, Any]) -> dict[str, Any]:
        if meta.get("answer"):
            return {"answer": str(meta["answer"])}
        return {}


# ---------------------------------------------------------------------------
# 数学（阶段二）
# ---------------------------------------------------------------------------


_MATH_KEYWORDS: dict[str, tuple[str, ...]] = {
    "一元一次方程": ("一元一次", "一次方程"),
    "二元一次方程组": ("二元一次", "方程组"),
    "函数": ("函数", "f(x)", "y="),
    "几何证明": ("证明", "全等", "相似"),
    "概率统计": ("概率", "统计", "平均数"),
    "数列": ("数列", "等差", "等比"),
    "三角函数": ("sin", "cos", "tan", "三角"),
    "导数": ("导数", "求导", "微分"),
}


class MathExtractor(BaseExtractor):
    name = "math"
    subject = "数学"

    def _guess_knowledge_points(self, text: str, meta: dict[str, Any]) -> list[str]:
        if meta.get("knowledge_points"):
            return list(meta["knowledge_points"])
        hits: list[str] = []
        for kp, kws in _MATH_KEYWORDS.items():
            if any(kw in text for kw in kws):
                hits.append(kp)
        return hits or ["通用数学"]


# ---------------------------------------------------------------------------
# 物理（阶段四 4.1）
# ---------------------------------------------------------------------------


_PHYSICS_KEYWORDS: dict[str, tuple[str, ...]] = {
    "力学-牛顿第二定律": ("牛顿第二定律", "F=ma", "加速度"),
    "力学-受力分析": ("受力分析", "力的合成", "摩擦力"),
    "运动学": ("匀速", "匀变速", "位移", "速度"),
    "电学-欧姆定律": ("欧姆定律", "I=U/R", "电压", "电流"),
    "电学-电路分析": ("串联", "并联", "电路", "电阻"),
    "电磁感应": ("电磁感应", "法拉第", "磁通量"),
    "光学": ("折射", "反射", "透镜", "光的"),
    "热学": ("比热容", "内能", "温度", "热量"),
    "原子物理": ("原子", "核反应", "放射性"),
}


class PhysicsExtractor(BaseExtractor):
    name = "physics"
    subject = "物理"

    def _guess_knowledge_points(self, text: str, meta: dict[str, Any]) -> list[str]:
        if meta.get("knowledge_points"):
            return list(meta["knowledge_points"])
        hits: list[str] = []
        for kp, kws in _PHYSICS_KEYWORDS.items():
            if any(kw in text for kw in kws):
                hits.append(kp)
        return hits or ["通用物理"]


# ---------------------------------------------------------------------------
# 化学（阶段四 4.2）
# ---------------------------------------------------------------------------


_CHEMISTRY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "化学反应方程式": ("化学方程式", "反应", "生成"),
    "酸碱盐": ("酸", "碱", "盐", "pH"),
    "氧化还原": ("氧化", "还原", "电子转移"),
    "元素周期律": ("元素周期表", "同周期", "同主族"),
    "化学键与分子结构": ("化学键", "共价键", "离子键"),
    "有机化学基础": ("甲烷", "乙醇", "有机", "官能团"),
    "化学实验": ("实验", "滴定", "过滤", "蒸馏"),
    "物质的量": ("物质的量", "摩尔", "n=", "mol"),
}


class ChemistryExtractor(BaseExtractor):
    name = "chemistry"
    subject = "化学"

    def _guess_knowledge_points(self, text: str, meta: dict[str, Any]) -> list[str]:
        if meta.get("knowledge_points"):
            return list(meta["knowledge_points"])
        hits: list[str] = []
        for kp, kws in _CHEMISTRY_KEYWORDS.items():
            if any(kw in text for kw in kws):
                hits.append(kp)
        return hits or ["通用化学"]


# ---------------------------------------------------------------------------
# 生物（阶段四 4.3）
# ---------------------------------------------------------------------------


_BIOLOGY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "细胞结构": ("细胞", "细胞膜", "细胞核", "线粒体"),
    "遗传规律": ("遗传", "基因", "孟德尔", "染色体"),
    "生态系统": ("生态系统", "食物链", "种群", "群落"),
    "光合作用与呼吸": ("光合作用", "呼吸作用", "叶绿体"),
    "人体生理": ("心脏", "血液", "消化", "神经"),
    "进化": ("进化", "自然选择", "物种"),
    "分子生物学": ("DNA", "RNA", "蛋白质", "基因"),
    "植物生理": ("蒸腾作用", "根", "叶", "种子"),
}


class BiologyExtractor(BaseExtractor):
    name = "biology"
    subject = "生物"

    def _guess_knowledge_points(self, text: str, meta: dict[str, Any]) -> list[str]:
        if meta.get("knowledge_points"):
            return list(meta["knowledge_points"])
        hits: list[str] = []
        for kp, kws in _BIOLOGY_KEYWORDS.items():
            if any(kw in text for kw in kws):
                hits.append(kp)
        return hits or ["通用生物"]


# ---------------------------------------------------------------------------
# 学科分发
# ---------------------------------------------------------------------------


_REGISTRY: dict[str, type[BaseExtractor]] = {
    "math": MathExtractor,
    "physics": PhysicsExtractor,
    "chemistry": ChemistryExtractor,
    "biology": BiologyExtractor,
}


def get_extractor(subject: str) -> BaseExtractor:
    """按学科名获取抽取器实例；未知学科回退到 BaseExtractor。"""
    cls = _REGISTRY.get(subject.lower(), BaseExtractor)
    return cls()


def all_subjects() -> Iterable[str]:
    return tuple(_REGISTRY.keys())
