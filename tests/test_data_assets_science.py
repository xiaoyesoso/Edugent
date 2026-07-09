"""阶段四：理科全学段入库（数据资产流水线 + Sub Agent 接入）自动化测试。"""
from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from typing import Any

import pytest

from classmind.data_assets.assets import (
    AssetStore,
    FigureRecord,
    KeyDifficultyRecord,
)
from classmind.data_assets.audit import (
    AuditDecision,
    AuditMode,
    DualAudit,
    HumanAuditResult,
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
from classmind.data_assets.pipeline import AssetPipeline


# ---------------------------------------------------------------------------
# Requirement: 4.1 物理全学段题目结构化抽取
# ---------------------------------------------------------------------------


class TestPhysicsExtraction:
    def test_physics_extractor_basic(self) -> None:
        ex = PhysicsExtractor()
        r = ex.extract({"id": "phy-1", "text": "一个物体在光滑面上受到 F=ma 的牛顿第二定律，求加速度"})
        assert r.subject == "physics"
        assert "力学-牛顿第二定律" in r.knowledge_points

    def test_physics_circuit_topic(self) -> None:
        ex = PhysicsExtractor()
        r = ex.extract({"id": "phy-2", "text": "在串联电路中测得电流 I=U/R，求总电阻"})
        assert "电学-欧姆定律" in r.knowledge_points or "电学-电路分析" in r.knowledge_points

    def test_physics_difficulty_hard(self) -> None:
        ex = PhysicsExtractor()
        r = ex.extract({"id": "phy-3", "text": "综合压轴题：探究电磁感应中磁通量的变化"})
        assert r.difficulty == "hard"

    def test_physics_type_choice(self) -> None:
        ex = PhysicsExtractor()
        r = ex.extract({"id": "phy-4", "text": "下列说法正确的是（ A ）"})
        assert r.question_type == "选择"


# ---------------------------------------------------------------------------
# Requirement: 4.2 化学全学段题目结构化抽取
# ---------------------------------------------------------------------------


class TestChemistryExtraction:
    def test_chemistry_extractor_basic(self) -> None:
        ex = ChemistryExtractor()
        r = ex.extract({"id": "chem-1", "text": "请写出该化学方程式并配平：H2 + O2 → H2O"})
        assert r.subject == "chemistry"
        assert "化学反应方程式" in r.knowledge_points

    def test_chemistry_organic(self) -> None:
        ex = ChemistryExtractor()
        r = ex.extract({"id": "chem-2", "text": "乙醇与钠反应，官能团是什么？"})
        assert "有机化学基础" in r.knowledge_points

    def test_chemistry_redox(self) -> None:
        ex = ChemistryExtractor()
        r = ex.extract({"id": "chem-3", "text": "分析该氧化还原反应中的电子转移"})
        assert "氧化还原" in r.knowledge_points


# ---------------------------------------------------------------------------
# Requirement: 4.3 生物全学段题目结构化抽取
# ---------------------------------------------------------------------------


class TestBiologyExtraction:
    def test_biology_extractor_basic(self) -> None:
        ex = BiologyExtractor()
        r = ex.extract({"id": "bio-1", "text": "线粒体在细胞中起什么作用？"})
        assert r.subject == "biology"
        assert "细胞结构" in r.knowledge_points

    def test_biology_genetics(self) -> None:
        ex = BiologyExtractor()
        r = ex.extract({"id": "bio-2", "text": "孟德尔遗传规律中基因的分离定律"})
        assert "遗传规律" in r.knowledge_points

    def test_biology_photosynthesis(self) -> None:
        ex = BiologyExtractor()
        r = ex.extract({"id": "bio-3", "text": "叶绿体中光合作用的暗反应阶段"})
        assert "光合作用与呼吸" in r.knowledge_points


# ---------------------------------------------------------------------------
# Requirement: 4.1-4.3 学科分发
# ---------------------------------------------------------------------------


class TestExtractorDispatch:
    def test_get_extractor_physics(self) -> None:
        assert isinstance(get_extractor("physics"), PhysicsExtractor)

    def test_get_extractor_chemistry(self) -> None:
        assert isinstance(get_extractor("chemistry"), ChemistryExtractor)

    def test_get_extractor_biology(self) -> None:
        assert isinstance(get_extractor("biology"), BiologyExtractor)

    def test_get_extractor_math(self) -> None:
        assert isinstance(get_extractor("math"), MathExtractor)

    def test_get_extractor_unknown_fallback(self) -> None:
        assert isinstance(get_extractor("unknown-subject"), BaseExtractor)


# ---------------------------------------------------------------------------
# Requirement: 4.4 机器审核 + 人工抽检 5% 双审
# ---------------------------------------------------------------------------


@dataclass
class _StrictHuman:
    """测试桩：始终 PASS。"""

    def audit(self, item: ExtractionResult) -> HumanAuditResult:
        return HumanAuditResult(decision=AuditDecision.PASS, auditor="strict")


@dataclass
class _StrictRejectHuman:
    """测试桩：抽到的题全部 REJECT，触发 98% 回退。"""

    def audit(self, item: ExtractionResult) -> HumanAuditResult:
        return HumanAuditResult(decision=AuditDecision.REJECT, auditor="rejector")


class TestDualAudit:
    def test_machine_only_audit(self) -> None:
        items = [
            ExtractionResult(question_id="q1", subject="physics", knowledge_points=["力学"]),
            ExtractionResult(question_id="q2", subject="physics", knowledge_points=[]),  # 缺 kp
        ]
        mode, results = DualAudit().audit_batch(items)
        assert mode == AuditMode.DUAL_DEFAULT
        assert results[0]["final"] == AuditDecision.PASS
        assert results[1]["final"] == AuditDecision.REJECT

    def test_dual_5pct_sampling_deterministic(self) -> None:
        items = [
            ExtractionResult(question_id=f"q{i}", subject="physics", knowledge_points=["力学"])
            for i in range(100)
        ]
        # 用固定种子；至少会被抽到 0~10 个，比例 <= 5%
        audit = DualAudit(rng=random.Random(42))
        _mode, results = audit.audit_batch(items, human_auditor=_StrictHuman())
        sampled = [e for e in results if "human" in e and e["human"] is not None]
        assert len(sampled) <= 5  # 100 题 × 5% = 5 个

    def test_low_pass_rate_triggers_full_human_fallback(self) -> None:
        # 5% 抽到题若全部 reject < 98% 通过率 → 触发 full_human
        items = [
            ExtractionResult(question_id=f"q{i}", subject="physics", knowledge_points=["力学"])
            for i in range(20)
        ]
        # 提高抽样比例让抽样数固定
        audit = DualAudit(sample_ratio=1.0, rng=random.Random(0))
        mode, results = audit.audit_batch(items, human_auditor=_StrictRejectHuman())
        assert mode == AuditMode.FULL_HUMAN
        # 所有题被人工覆盖
        assert all(e.get("human") is not None for e in results)
        assert all(e["final"] == AuditDecision.REJECT for e in results)

    def test_high_pass_rate_keeps_dual_mode(self) -> None:
        items = [
            ExtractionResult(question_id=f"q{i}", subject="physics", knowledge_points=["力学"])
            for i in range(20)
        ]
        audit = DualAudit(sample_ratio=1.0, rng=random.Random(0))
        mode, _ = audit.audit_batch(items, human_auditor=_StrictHuman())
        assert mode == AuditMode.DUAL_DEFAULT  # 100% 通过 → 不升级

    def test_forced_full_human_mode(self) -> None:
        items = [
            ExtractionResult(question_id="q1", subject="physics", knowledge_points=["力学"])
        ]
        mode, results = DualAudit().audit_batch(items, forced_mode=AuditMode.FULL_HUMAN)
        assert mode == AuditMode.FULL_HUMAN
        assert results[0]["final"] == AuditDecision.NEEDS_REVIEW  # 没人工桩 → needs review


# ---------------------------------------------------------------------------
# Requirement: 4.5 教学重难点 + 教材配图资产入库（含版权 + 300dpi）
# ---------------------------------------------------------------------------


class TestAssetStore:
    def test_figure_rejected_without_copyright(self) -> None:
        store = AssetStore()
        ok, reasons = store.add_figure(FigureRecord(
            subject="physics", grade="高一", figure_id="fig-1", dpi=600,
        ))
        assert not ok
        assert any("版权" in r for r in reasons)

    def test_figure_rejected_below_300dpi(self) -> None:
        store = AssetStore()
        ok, reasons = store.add_figure(FigureRecord(
            subject="physics", grade="高一", figure_id="fig-1",
            copyright_source="人教版", dpi=200,
        ))
        assert not ok
        assert any("300dpi" in r for r in reasons)

    def test_figure_accepted_with_all_conditions(self) -> None:
        store = AssetStore()
        ok, _ = store.add_figure(FigureRecord(
            subject="physics", grade="高一", figure_id="fig-1",
            copyright_source="人教版", dpi=600,
            knowledge_points=["力学-牛顿第二定律"],
        ))
        assert ok
        figs = store.find_figures(subject="physics", grade="高一", knowledge_point="力学-牛顿第二定律")
        assert len(figs) == 1

    def test_figure_rejected_without_subject_or_grade(self) -> None:
        store = AssetStore()
        ok, reasons = store.add_figure(FigureRecord(
            subject="", grade="", figure_id="fig-1",
            copyright_source="x", dpi=600,
        ))
        assert not ok

    def test_key_difficulty_requires_reference(self) -> None:
        store = AssetStore()
        ok, reasons = store.add_key_difficulty(KeyDifficultyRecord(
            subject="physics", grade="高一", knowledge_point="力学",
        ))
        assert not ok
        assert any("引用" in r for r in reasons)

    def test_key_difficulty_accepted(self) -> None:
        store = AssetStore()
        ok, _ = store.add_key_difficulty(KeyDifficultyRecord(
            subject="physics", grade="高一", knowledge_point="力学",
            references=["人教版必修一第三章"],
        ))
        assert ok
        out = store.find_key_difficulties(subject="physics", grade="高一", knowledge_point="力学")
        assert len(out) == 1

    def test_figure_duplicate_rejected(self) -> None:
        store = AssetStore()
        f = FigureRecord(subject="x", grade="y", figure_id="dup",
                         copyright_source="src", dpi=600)
        assert store.add_figure(f)[0] is True
        ok, reasons = store.add_figure(f)
        assert not ok
        assert any("已存在" in r for r in reasons)

    def test_stats_counts(self) -> None:
        store = AssetStore()
        store.add_figure(FigureRecord(
            subject="x", grade="y", figure_id="f1",
            copyright_source="src", dpi=600,
        ))
        store.add_key_difficulty(KeyDifficultyRecord(
            subject="x", grade="y", knowledge_point="kp",
            references=["r1"],
        ))
        st = store.stats()
        assert st["figure_count"] == 1
        assert st["key_difficulty_count"] == 1


# ---------------------------------------------------------------------------
# Requirement: 4.1-4.5 端到端流水线：抽 → 审 → 入库
# ---------------------------------------------------------------------------


class TestAssetPipeline:
    def test_pipeline_runs_three_stages(self) -> None:
        store = AssetStore()
        pipeline = AssetPipeline(store=store, human_auditor=_StrictHuman())
        questions = [
            {"id": "phy-1", "text": "牛顿第二定律 F=ma 求加速度", "meta": {"difficulty": "easy"}},
            {"id": "chem-1", "text": "写化学方程式并配平", "meta": {"difficulty": "medium"}},
            {"id": "bio-1", "text": "线粒体的作用", "meta": {"difficulty": "easy"}},
        ]
        report = pipeline.run(questions, subject="physics", grade="高一")
        assert report.stage_extract.passed == 3
        assert report.final_mode in (AuditMode.DUAL_DEFAULT, AuditMode.FULL_HUMAN)
        assert len(report.passed_question_ids) >= 1
        # store 内有 key_difficulty
        st = store.stats()
        assert st["key_difficulty_count"] >= 1

    def test_pipeline_with_invalid_questions(self) -> None:
        store = AssetStore()
        pipeline = AssetPipeline(store=store, human_auditor=_StrictHuman())
        # 空文本 + 缺答案 → 机器审核 reject
        questions = [
            {"id": "bad-1", "text": "", "meta": {}},
        ]
        report = pipeline.run(questions, subject="physics", grade="高一")
        assert report.stage_audit.rejected == 1

    def test_pipeline_low_pass_rate_triggers_full_human(self) -> None:
        store = AssetStore()
        # 抽 100% 抽样 + 全 reject → 触发回退
        audit = DualAudit(sample_ratio=1.0, rng=random.Random(0))
        pipeline = AssetPipeline(
            store=store,
            auditor=audit,
            human_auditor=_StrictRejectHuman(),
        )
        questions = [
            {"id": f"q-{i}", "text": "力学-牛顿第二定律 题目", "meta": {"difficulty": "medium"}}
            for i in range(5)
        ]
        report = pipeline.run(questions, subject="physics", grade="高一")
        assert report.final_mode == AuditMode.FULL_HUMAN
        assert all(q in report.rejected_question_ids for q in [f"q-{i}" for i in range(5)])


# ---------------------------------------------------------------------------
# Requirement: 4.6 理科全学段接入 Sub Agent (asset_lookup)
# ---------------------------------------------------------------------------


class TestAssetLookupSubAgent:
    def test_asset_lookup_sub_agent_basic(self) -> None:
        from classmind.core_loop.modules import Context
        from classmind.evaluation.tracer import TraceRecorder
        from classmind.sub_agents.asset_lookup import AssetLookupSubAgent

        store = AssetStore()
        store.add_figure(FigureRecord(
            subject="physics", grade="高一", figure_id="fig-n2",
            copyright_source="人教版", dpi=600,
            knowledge_points=["力学-牛顿第二定律"],
        ))
        store.add_key_difficulty(KeyDifficultyRecord(
            subject="physics", grade="高一", knowledge_point="力学-牛顿第二定律",
            difficulty_tags=["hard"], references=["课标"],
        ))

        agent = AssetLookupSubAgent(store=store)
        trace = TraceRecorder(scenario="self_study").start_trace()
        ctx = Context(
            user_input="牛顿第二定律",
            scenario="self_study",
            trace=trace,
            shared_state={"subject": "physics", "grade": "高一"},
        )
        r = asyncio.run(agent.run(ctx))
        assert r.success
        assert len(r.data["figures"]) == 1
        assert len(r.data["key_difficulties"]) == 1
        assert ctx.shared_state["asset_lookup"]["figures"][0]["figure_id"] == "fig-n2"

    def test_asset_lookup_registered_in_skill_registry(self) -> None:
        from classmind.skills.registry import SkillRegistry
        from classmind.sub_agents.registry_helper import register_asset_lookup

        store = AssetStore()
        reg = SkillRegistry()
        register_asset_lookup(reg, store)
        assert reg.get("asset_lookup") is not None

    def test_asset_lookup_via_skill_registry(self) -> None:
        from classmind.core_loop.modules import Context
        from classmind.evaluation.tracer import TraceRecorder
        from classmind.skills.registry import SkillRegistry
        from classmind.sub_agents.registry_helper import register_asset_lookup

        store = AssetStore()
        store.add_figure(FigureRecord(
            subject="chemistry", grade="高二", figure_id="fig-chem-1",
            copyright_source="人教版", dpi=600,
            knowledge_points=["氧化还原"],
        ))
        reg = SkillRegistry()
        register_asset_lookup(reg, store)
        trace = TraceRecorder(scenario="self_study").start_trace()
        ctx = Context(
            user_input="氧化还原",
            scenario="self_study",
            trace=trace,
            shared_state={"subject": "chemistry", "grade": "高二"},
        )
        out = reg.invoke("asset_lookup", ctx)
        assert out["figures"][0]["figure_id"] == "fig-chem-1"
