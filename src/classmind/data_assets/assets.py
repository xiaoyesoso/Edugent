"""资产库：教学重难点 + 教材配图（spec working-context-memory）。

入库校验：
- 教材配图：必须满足 版权来源 + >= 300dpi + 学段/学科 三个条件，缺一拒绝
- 教学重难点：必填 学段 / 学科 / 知识点，至少 1 个引用来源
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable


class AssetType(str, Enum):
    KEY_DIFFICULTY = "key_difficulty"
    FIGURE = "figure"


@dataclass
class Asset:
    asset_id: str
    asset_type: AssetType
    subject: str
    grade: str
    payload: dict[str, Any]
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "asset_type": self.asset_type.value,
            "subject": self.subject,
            "grade": self.grade,
            "payload": dict(self.payload),
            "source": self.source,
        }


@dataclass
class KeyDifficultyRecord:
    """教学重难点记录（spec 资产类型之一）。"""

    subject: str
    grade: str
    knowledge_point: str
    difficulty_tags: list[str] = field(default_factory=list)
    teaching_tips: str = ""
    references: list[str] = field(default_factory=list)  # 引用来源（教材/课标等）

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "grade": self.grade,
            "knowledge_point": self.knowledge_point,
            "difficulty_tags": list(self.difficulty_tags),
            "teaching_tips": self.teaching_tips,
            "references": list(self.references),
        }


@dataclass
class FigureRecord:
    """教材配图记录（spec 资产类型之一）。"""

    subject: str
    grade: str
    figure_id: str
    caption: str = ""
    copyright_source: str = ""  # 缺则拒入
    dpi: int = 0  # < 300 拒入
    knowledge_points: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "grade": self.grade,
            "figure_id": self.figure_id,
            "caption": self.caption,
            "copyright_source": self.copyright_source,
            "dpi": self.dpi,
            "knowledge_points": list(self.knowledge_points),
        }

    def is_valid(self) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if not self.copyright_source:
            reasons.append("缺版权来源")
        if self.dpi < 300:
            reasons.append(f"清晰度 {self.dpi}dpi < 300dpi")
        if not self.subject or not self.grade:
            reasons.append("缺学段/学科标签")
        return (len(reasons) == 0, reasons)


class AssetStore:
    """轻量级资产库：内存实现。生产可换向量库 / SQL。"""

    def __init__(self) -> None:
        self._figures: dict[str, FigureRecord] = {}
        self._key_difficulties: list[KeyDifficultyRecord] = []

    # --- CRUD ---
    def add_figure(self, rec: FigureRecord) -> tuple[bool, list[str]]:
        ok, reasons = rec.is_valid()
        if not ok:
            return False, reasons
        if rec.figure_id in self._figures:
            return False, [f"figure_id={rec.figure_id} 已存在"]
        self._figures[rec.figure_id] = rec
        return True, []

    def add_key_difficulty(self, rec: KeyDifficultyRecord) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if not rec.subject or not rec.grade or not rec.knowledge_point:
            reasons.append("缺学段/学科/知识点")
        if not rec.references:
            reasons.append("缺引用来源")
        if reasons:
            return False, reasons
        self._key_difficulties.append(rec)
        return True, []

    # --- 查询 ---
    def find_figures(
        self,
        subject: str | None = None,
        grade: str | None = None,
        knowledge_point: str | None = None,
    ) -> list[FigureRecord]:
        out: list[FigureRecord] = []
        for f in self._figures.values():
            if subject and f.subject != subject:
                continue
            if grade and f.grade != grade:
                continue
            if knowledge_point and knowledge_point not in f.knowledge_points:
                continue
            out.append(f)
        return out

    def find_key_difficulties(
        self,
        subject: str | None = None,
        grade: str | None = None,
        knowledge_point: str | None = None,
    ) -> list[KeyDifficultyRecord]:
        out: list[KeyDifficultyRecord] = []
        for r in self._key_difficulties:
            if subject and r.subject != subject:
                continue
            if grade and r.grade != grade:
                continue
            if knowledge_point and r.knowledge_point != knowledge_point:
                continue
            out.append(r)
        return out

    # --- 统计 ---
    def stats(self) -> dict[str, int]:
        return {
            "figure_count": len(self._figures),
            "key_difficulty_count": len(self._key_difficulties),
        }

    def all_assets(self) -> Iterable[Asset]:
        for f in self._figures.values():
            yield Asset(
                asset_id=f.figure_id,
                asset_type=AssetType.FIGURE,
                subject=f.subject,
                grade=f.grade,
                payload=f.to_dict(),
                source=f.copyright_source,
            )
        for r in self._key_difficulties:
            yield Asset(
                asset_id=f"kd::{r.subject}::{r.grade}::{r.knowledge_point}",
                asset_type=AssetType.KEY_DIFFICULTY,
                subject=r.subject,
                grade=r.grade,
                payload=r.to_dict(),
                source=";".join(r.references),
            )
