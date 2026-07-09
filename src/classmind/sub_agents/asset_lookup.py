"""资产检索 Sub Agent（spec 阶段四 4.6「理科全学段接入 Sub Agent」）。

- 输入：subject / grade / knowledge_points
- 输出：匹配的教学重难点 + 教材配图列表
- 复用公共 Skill 样板间（`SkillRegistry`）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from classmind.core_loop.modules import Context, ModuleResult
from classmind.data_assets.assets import AssetStore


@dataclass
class AssetLookupSubAgent:
    """按 subject/grade/kp 拉取教学重难点 + 教材配图。"""

    name: str = "asset_lookup"
    store: AssetStore = field(default_factory=AssetStore)

    async def run(self, ctx: Context) -> ModuleResult:
        kps: list[str] = list(ctx.shared_state.get("knowledge_points") or [])
        subject = str(ctx.shared_state.get("subject") or ctx.scenario or "").strip() or None
        grade = str(ctx.shared_state.get("grade") or "").strip() or None
        # 兼容从 user_input 兜底
        if not kps and ctx.user_input:
            kps = [ctx.user_input]

        figures: list[dict[str, Any]] = []
        kd: list[dict[str, Any]] = []
        for kp in kps:
            for f in self.store.find_figures(subject=subject, grade=grade, knowledge_point=kp):
                figures.append(f.to_dict())
            for r in self.store.find_key_difficulties(
                subject=subject, grade=grade, knowledge_point=kp
            ):
                kd.append(r.to_dict())

        result = {
            "subject": subject,
            "grade": grade,
            "knowledge_points": kps,
            "figures": figures,
            "key_difficulties": kd,
        }
        ctx.shared_state["asset_lookup"] = result
        return ModuleResult(success=True, data=result)
