"""working-context-memory spec 自动化测试。

对应 openspec/changes/classmind/specs/working-context-memory/spec.md：
- 教学垂类数据资产生产
- 跨会话记忆管理
- 资产清洗与入库时间窗

未实现项用 @pytest.mark.xfail 标记。
"""
from __future__ import annotations

import asyncio

import pytest

from classmind.core_loop.modules import (
    Context,
    MemoryModule,
)


# ===========================================================================
# Requirement: 教学垂类数据资产生产
# ===========================================================================

# --- Scenario: 题目结构化抽取入库 ---
class TestQuestionExtraction:
    """spec: 题目流水线 = 机器审核 + 人工抽检 5%，抽检通过率 < 98% 时回退全量人工。"""

    @pytest.mark.xfail(reason="任务 2.7~2.8 - 题目结构化抽取流水线尚未实现", strict=False)
    def test_machine_extraction_returns_structured_fields(self) -> None:
        from classmind.data.assets.questions import QuestionPipeline  # type: ignore[import-not-found]

        p = QuestionPipeline()
        result = p.extract("解方程 2x + 5 = 13")
        assert result.knowledge_points
        assert result.question_type
        assert result.difficulty in ("easy", "medium", "hard")
        assert isinstance(result.answer_struct.steps, list)

    @pytest.mark.xfail(reason="任务 2.9 - 双审机制尚未实现", strict=False)
    def test_low_sample_pass_rate_triggers_full_manual(self) -> None:
        from classmind.data.assets.questions import QuestionPipeline  # type: ignore[import-not-found]

        p = QuestionPipeline()
        # 模拟 5% 抽检通过率 90% < 98% → 应回退全量人工
        p.feed_manual_samples([(q, False) for q in p.batch_load(100)])
        assert p.mode == "full_manual"


# --- Scenario: 教材配图与版权审核 ---
class TestImageAssetReview:
    """spec: 教材配图必须校验版权、清晰度 (>= 300dpi)、学段/学科打标。"""

    @pytest.mark.xfail(reason="任务 2.10 - 教材配图入库尚未实现", strict=False)
    def test_low_dpi_image_rejected(self) -> None:
        from classmind.data.assets.images import ImageAssetPipeline  # type: ignore[import-not-found]

        p = ImageAssetPipeline()
        with pytest.raises(ValueError):
            p.ingest(path="bad.jpg", dpi=72, copyright="cc-by", stage="junior", subject="math")

    @pytest.mark.xfail(reason="任务 2.10 - 教材配图入库尚未实现", strict=False)
    def test_missing_copyright_rejected(self) -> None:
        from classmind.data.assets.images import ImageAssetPipeline  # type: ignore[import-not-found]

        p = ImageAssetPipeline()
        with pytest.raises(ValueError):
            p.ingest(path="ok.jpg", dpi=300, copyright=None, stage="senior", subject="math")


# ===========================================================================
# Requirement: 跨会话记忆管理
# ===========================================================================

# --- Scenario: 短期记忆覆盖单次会话 ---
class TestShortTermMemory:
    """spec: 30 分钟内同会话连续提问 → context 携带前文；30 分钟后清理。"""

    def test_short_term_memory_carries_context(self) -> None:
        from classmind.memory.short_term import ShortTermMemory

        stm = ShortTermMemory(ttl_minutes=30)
        stm.append("u-1", "解方程 2x + 5 = 13")
        stm.append("u-1", "那 3x - 7 = 11 呢？")
        ctx = stm.context_for("u-1")
        assert "2x + 5 = 13" in ctx and "3x - 7 = 11" in ctx

    def test_short_term_memory_expires_after_30min(self) -> None:
        from classmind.memory.short_term import ShortTermMemory

        stm = ShortTermMemory(ttl_minutes=30)
        stm.append("u-1", "1")
        # 推进内部时钟到 31 分钟之后
        stm._advance_clock(31 * 60)
        stm.sweep_expired()
        assert stm.context_for("u-1") == ""


# --- Scenario: 中期记忆跨会话 ---
class TestMediumTermMemory:
    """spec: 24h 内跨会话加载错题 / 薄弱知识点 / 最近 5 次交互。"""

    def test_medium_term_memory_within_24h(self) -> None:
        from classmind.memory.medium_term import MediumTermMemory

        mtm = MediumTermMemory(ttl_hours=24)
        mtm.record_interaction(
            "u-1",
            question="2x + 5 = 13",
            is_correct=False,
            knowledge_points=["一元一次方程"],
        )
        ctx = mtm.context_for("u-1")
        assert "2x + 5 = 13" in ctx["recent_wrong_questions"]
        assert "一元一次方程" in ctx["weak_points"]

    def test_medium_term_memory_keeps_last_5_interactions(self) -> None:
        from classmind.memory.medium_term import MediumTermMemory

        mtm = MediumTermMemory(ttl_hours=24)
        for i in range(8):
            mtm.record_interaction("u-1", question=f"q-{i}")
        ctx = mtm.context_for("u-1")
        assert len(ctx["recent_interactions"]) == 5
        # 最近 5 次
        assert ctx["recent_interactions"][-1] == "q-7"


# --- Scenario: 长期记忆跨应用 ---
class TestLongTermMemory:
    """spec: 同一用户在不同 App 间共享画像。"""

    def test_long_term_profile_shared_across_apps(self) -> None:
        from classmind.memory.long_term import LongTermMemory

        ltm = LongTermMemory()
        ltm.update_profile("u-1", stage="junior", subject="math", wrong_stats={"一元一次方程": 3})
        # 自学 App 读
        p1 = ltm.get_profile("u-1", app="self_study")
        # 导学案读
        p2 = ltm.get_profile("u-1", app="lesson_plan")
        assert p1 == p2
        assert p1["stage"] == "junior" and p1["subject"] == "math"


# --- 长期记忆 PII 脱敏 ---
class TestLongTermMemoryPII:
    """spec: 长期记忆必须做 PII 脱敏与跨应用共享协议。"""

    def test_pii_is_masked_before_storage(self) -> None:
        from classmind.memory.long_term import LongTermMemory

        ltm = LongTermMemory(pii_safe=True)
        ltm.update_profile("u-1", phone="13800000000", id_card="110101199001011234")
        raw = ltm.raw_get("u-1")
        assert "13800000000" not in str(raw) and "110101199001011234" not in str(raw)

    def test_pii_off_keeps_raw(self) -> None:
        from classmind.memory.long_term import LongTermMemory

        ltm = LongTermMemory(pii_safe=False)
        ltm.update_profile("u-1", phone="13800000000")
        assert ltm.raw_get("u-1")["phone"] == "13800000000"

    def test_memory_module_writer_runs_in_context(self, make_context) -> None:
        """MemoryModule 默认会自动写入短期记忆 + 读取长/中期。"""
        called = []

        async def writer(ctx: Context) -> None:
            called.append(ctx.user_input)

        m = MemoryModule(writer=writer)
        r = asyncio.run(m.run(make_context(user_id="u-mem-1")))
        assert r.success
        assert called == ["解方程 2x + 5 = 13"]
        # 默认行为：长期画像（空）+ 中期 context（空 dict）
        assert r.data["long_term_profile"] == {}
        assert r.data["medium_term_context"] == {"recent_interactions": [], "recent_wrong_questions": [], "weak_points": []}


# --- 阶段三 3.5：自主学习场景接入三级记忆 ---
class TestSelfStudyMemoryIntegration:
    """3.5：自学 App demo 跑通三级记忆（短/中/长期）。"""

    def test_self_study_uses_three_tier_memory(self) -> None:
        from classmind.demo.self_study import build_self_study_orchestrator
        from classmind.runtime.llm import MockChatModel

        # 自定义 MemoryModule：共享 store
        from classmind.memory import (
            LongTermMemory,
            MediumTermMemory,
            ShortTermMemory,
        )

        stm = ShortTermMemory()
        mtm = MediumTermMemory()
        ltm = LongTermMemory()
        # 短期记忆里先注入"2x + 5 = 13"，表示上一会话的最后状态
        stm.append("u-9", "2x + 5 = 13")
        ltm.update_profile("u-9", stage="junior", subject="math", wrong_stats={"一元一次方程": 2})
        mtm.record_interaction(
            "u-9",
            question="2x + 5 = 13",
            is_correct=False,
            knowledge_points=["一元一次方程"],
        )

        mem_module = MemoryModule(
            short_term=stm,
            medium_term=mtm,
            long_term=ltm,
        )

        # 重组成一个 pipeline，把自己的 MemoryModule 灌进去
        from classmind.core_loop.orchestrator import Orchestrator
        from classmind.core_loop.pipeline import make_self_study_pipeline
        from classmind.core_loop.modules import (
            EvaluationModule,
        )
        from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
        from classmind.sub_agents.question_parser import QuestionParserSubAgent
        from classmind.sub_agents.tutor import TutorSubAgent

        model = MockChatModel()
        pipeline = make_self_study_pipeline(
            sub_agent_modules={
                "question_parser": QuestionParserSubAgent(model=model),
                "knowledge_graph": KnowledgeGraphSubAgent(model=model),
                "tutor": TutorSubAgent(model=model),
            },
            memory_module=mem_module,
            evaluation_module=EvaluationModule(),
        )
        orch = Orchestrator(pipeline=pipeline, scenario="self_study")
        result = asyncio.run(orch.run(user_input="3x - 7 = 11", user_id="u-9"))

        # 1) 短期记忆里应该累积两道题
        stm_ctx = stm.context_for("u-9")
        assert "2x + 5 = 13" in stm_ctx
        assert "3x - 7 = 11" in stm_ctx
        # 2) 长期画像没被覆盖
        profile = ltm.get_profile("u-9", app="self_study")
        assert profile["stage"] == "junior" and profile["subject"] == "math"
        # 3) 中期记忆里既有之前的错题也有新错题（mock tutor is_correct=True），
        #    但至少能看到原 weak_points
        mid = mtm.context_for("u-9")
        assert "一元一次方程" in mid["weak_points"]


# ===========================================================================
# Requirement: 资产清洗与入库时间窗
# ===========================================================================

# --- Scenario: 数学全学段入库 ---
class TestMathAssetIngestion:
    @pytest.mark.xfail(reason="任务 2.7~2.10 - 数学全学段入库尚未实现", strict=False)
    def test_math_full_stage_ingested(self) -> None:
        from classmind.data.assets.math import (  # type: ignore[import-not-found]
            MathAssetPipeline,
        )
        p = MathAssetPipeline()
        stats = p.ingest_full_stage()
        for stage in ("primary", "junior", "senior"):
            assert stats[stage]["ingested"] > 0
            assert stats[stage]["manual_review_rate"] == 0.05


# --- Scenario: 理科全学段入库 ---
class TestScienceAssetIngestion:
    @pytest.mark.xfail(reason="阶段四 - 理科入库尚未实现", strict=False)
    def test_science_full_stage_ingested(self) -> None:
        from classmind.data.assets.science import (  # type: ignore[import-not-found]
            ScienceAssetPipeline,
        )
        p = ScienceAssetPipeline()
        stats = p.ingest_full_stage()
        for sub in ("physics", "chemistry", "biology"):
            assert stats[sub]["ingested"] > 0
