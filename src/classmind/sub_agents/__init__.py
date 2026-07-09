"""classmind.sub_agents 公共样板间。

公共 Sub Agent 列表：
- QuestionParserSubAgent  题目结构化抽取
- KnowledgeGraphSubAgent  知识图谱检索
- TutorSubAgent           推题 / 讲题
- CodingAgent             教学可视化 coding agent
- AssetLookupSubAgent     资产检索（教学重难点 + 教材配图）
"""
from __future__ import annotations

from classmind.core_loop.modules import MemoryModule, Module
from classmind.sub_agents.asset_lookup import AssetLookupSubAgent
from classmind.sub_agents.coding_agent import CodingAgent
from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
from classmind.sub_agents.question_parser import QuestionParserSubAgent
from classmind.sub_agents.tutor import TutorSubAgent

__all__ = [
    "AssetLookupSubAgent",
    "CodingAgent",
    "KnowledgeGraphSubAgent",
    "MemoryModule",
    "Module",
    "QuestionParserSubAgent",
    "TutorSubAgent",
]
