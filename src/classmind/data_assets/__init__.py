"""教学垂类数据资产生产（spec working-context-memory）。

本包对应阶段二（数学）+ 阶段四（理科）的资产流水线：
- 题目结构化抽取：物理 / 化学 / 生物 / 数学共用 `BaseExtractor` 协议
- 机器 + 人工双审：5% 抽样人工，< 98% 通过率自动回退全量人工
- 资产入库：教学重难点（key_difficulty）+ 教材配图（figure）
"""
from __future__ import annotations

from classmind.data_assets.assets import (
    Asset,
    AssetStore,
    AssetType,
    FigureRecord,
    KeyDifficultyRecord,
)
from classmind.data_assets.audit import (
    AuditDecision,
    AuditMode,
    DualAudit,
    HumanAuditResult,
    MachineAuditResult,
)
from classmind.data_assets.extractors import (
    BaseExtractor,
    BiologyExtractor,
    ChemistryExtractor,
    ExtractionResult,
    MathExtractor,
    PhysicsExtractor,
    get_extractor,
)
from classmind.data_assets.pipeline import (
    AssetPipeline,
    PipelineReport,
    StageReport,
)

__all__ = [
    "Asset",
    "AssetPipeline",
    "AssetStore",
    "AssetType",
    "AuditDecision",
    "AuditMode",
    "BaseExtractor",
    "BiologyExtractor",
    "ChemistryExtractor",
    "DualAudit",
    "ExtractionResult",
    "FigureRecord",
    "HumanAuditResult",
    "KeyDifficultyRecord",
    "MachineAuditResult",
    "MathExtractor",
    "PhysicsExtractor",
    "PipelineReport",
    "StageReport",
    "get_extractor",
]
