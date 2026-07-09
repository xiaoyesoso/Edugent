"""数据资产流水线：抽取 → 双审 → 入库（spec 阶段二 / 阶段四）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from classmind.data_assets.assets import AssetStore, FigureRecord, KeyDifficultyRecord
from classmind.data_assets.audit import (
    AuditDecision,
    AuditMode,
    DualAudit,
    HumanAuditor,
)
from classmind.data_assets.extractors import (
    BaseExtractor,
    ExtractionResult,
    get_extractor,
)


@dataclass
class StageReport:
    stage: str
    total: int
    passed: int
    rejected: int
    needs_review: int
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "total": self.total,
            "passed": self.passed,
            "rejected": self.rejected,
            "needs_review": self.needs_review,
            **self.extra,
        }


@dataclass
class PipelineReport:
    subject: str
    grade: str
    stage_extract: StageReport
    stage_audit: StageReport
    stage_store: StageReport
    final_mode: AuditMode
    passed_question_ids: list[str]
    rejected_question_ids: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "grade": self.grade,
            "final_mode": self.final_mode.value,
            "stage_extract": self.stage_extract.to_dict(),
            "stage_audit": self.stage_audit.to_dict(),
            "stage_store": self.stage_store.to_dict(),
            "passed_question_ids": list(self.passed_question_ids),
            "rejected_question_ids": list(self.rejected_question_ids),
        }


class AssetPipeline:
    """数据资产流水线。

    串联：抽题 → 双审 → 入库；每阶段产出一份 StageReport。
    入库的对象：每道通过的题 → 写入 `AssetStore` 中的 `KeyDifficultyRecord`。
    """

    def __init__(
        self,
        *,
        store: AssetStore | None = None,
        auditor: DualAudit | None = None,
        human_auditor: HumanAuditor | None = None,
    ) -> None:
        self.store = store or AssetStore()
        self.auditor = auditor or DualAudit()
        self.human_auditor = human_auditor

    def run(
        self,
        questions: list[dict[str, Any]],
        *,
        subject: str,
        grade: str,
        extract_fn: Callable[[BaseExtractor, dict[str, Any]], ExtractionResult] | None = None,
    ) -> PipelineReport:
        extract_fn = extract_fn or self._default_extract
        extractor = get_extractor(subject)

        # 1) 抽取
        extracted: list[ExtractionResult] = []
        extract_passed = 0
        for q in questions:
            try:
                r = extract_fn(extractor, q)
                if not r.question_id:
                    r.question_id = str(q.get("id") or f"q-{len(extracted)}")
                extracted.append(r)
                extract_passed += 1
            except Exception as e:  # noqa: BLE001
                extracted.append(
                    ExtractionResult(
                        question_id=str(q.get("id") or f"q-{len(extracted)}"),
                        subject=subject,
                        raw_text=str(e),
                        extractor=extractor.name,
                    )
                )
        stage_extract = StageReport(
            stage="extract",
            total=len(questions),
            passed=extract_passed,
            rejected=len(questions) - extract_passed,
            needs_review=0,
            extra={"subject": subject, "extractor": extractor.name},
        )

        # 2) 双审
        final_mode, audit_results = self.auditor.audit_batch(extracted, self.human_auditor)
        passed = [e for e in audit_results if e["final"] == AuditDecision.PASS]
        rejected = [e for e in audit_results if e["final"] == AuditDecision.REJECT]
        needs = [e for e in audit_results if e["final"] == AuditDecision.NEEDS_REVIEW]
        stage_audit = StageReport(
            stage="audit",
            total=len(audit_results),
            passed=len(passed),
            rejected=len(rejected),
            needs_review=len(needs),
            extra={"final_mode": final_mode.value},
        )

        # 3) 入库
        store_passed = 0
        store_rejected = 0
        for entry in passed:
            r = extracted[entry["index"]]
            rec = KeyDifficultyRecord(
                subject=subject,
                grade=grade,
                knowledge_point=(r.knowledge_points or ["通用"])[0],
                difficulty_tags=[r.difficulty],
                teaching_tips="",
                references=[f"question_id={r.question_id}"],
            )
            ok, _ = self.store.add_key_difficulty(rec)
            if ok:
                store_passed += 1
            else:
                store_rejected += 1
        stage_store = StageReport(
            stage="store",
            total=len(passed),
            passed=store_passed,
            rejected=store_rejected,
            needs_review=0,
        )

        return PipelineReport(
            subject=subject,
            grade=grade,
            stage_extract=stage_extract,
            stage_audit=stage_audit,
            stage_store=stage_store,
            final_mode=final_mode,
            passed_question_ids=[extracted[e["index"]].question_id for e in passed],
            rejected_question_ids=[extracted[e["index"]].question_id for e in rejected],
        )

    def _default_extract(
        self, extractor: BaseExtractor, q: dict[str, Any]
    ) -> ExtractionResult:
        return extractor.extract(q, meta=q.get("meta") or {})
