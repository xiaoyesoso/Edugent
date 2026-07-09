"""机器 + 人工双审机制（spec working-context-memory Scenario「题目结构化抽取入库」）。

- 机器审核 100% 覆盖：必填字段、知识点命中、答案结构
- 人工抽检 5%：传入的 `human_auditor` 决定是否通过
- 抽检通过率 < 98% → 自动回退到全量人工
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Protocol

from classmind.data_assets.extractors import ExtractionResult


class AuditDecision(str, Enum):
    PASS = "pass"
    REJECT = "reject"
    NEEDS_REVIEW = "needs_review"


class AuditMode(str, Enum):
    MACHINE_ONLY = "machine_only"
    DUAL_DEFAULT = "dual_5pct"  # 5% 人工抽样
    FULL_HUMAN = "full_human"  # 阶段二自动回退目标


@dataclass
class MachineAuditResult:
    decision: AuditDecision
    reasons: list[str] = field(default_factory=list)
    score: float = 1.0  # 0~1 机器置信度


@dataclass
class HumanAuditResult:
    decision: AuditDecision
    auditor: str = "anon"
    reason: str = ""


class HumanAuditor(Protocol):
    """人工审核员协议；可由测试桩或 Web 审核台实现。"""

    def audit(self, item: ExtractionResult) -> HumanAuditResult: ...


@dataclass
class DualAudit:
    """双审器：

    - 机器审核必过：缺知识/无答案/题型 unknown → reject
    - 人工抽样：默认 5%，`sample_ratio` 可调
    - 抽检通过率 < 98% → 自动切 `full_human`
    """

    machine_checker: Callable[[ExtractionResult], MachineAuditResult] | None = None
    sample_ratio: float = 0.05
    pass_threshold: float = 0.98
    rng: random.Random | None = None

    def __post_init__(self) -> None:
        self.rng = self.rng or random.Random(0)

    # --- 机器审核默认实现 ---
    def default_machine_check(self, item: ExtractionResult) -> MachineAuditResult:
        reasons: list[str] = []
        score = 1.0
        if not item.knowledge_points:
            reasons.append("知识点为空")
            score -= 0.5
        if item.question_type == "unknown":
            reasons.append("题型未识别")
            score -= 0.3
        if not item.answer_structure and "证明" not in item.raw_text:
            reasons.append("答案结构为空")
            score -= 0.2
        if not item.raw_text.strip():
            reasons.append("原文为空")
            score = 0.0
        decision = AuditDecision.PASS if not reasons else AuditDecision.REJECT
        return MachineAuditResult(decision=decision, reasons=reasons, score=max(score, 0.0))

    # --- 入口 ---
    def audit_batch(
        self,
        items: list[ExtractionResult],
        human_auditor: HumanAuditor | None = None,
        *,
        forced_mode: AuditMode | None = None,
    ) -> tuple[AuditMode, list[dict[str, Any]]]:
        """对一批抽取结果执行双审。

        Returns: `(最终运行模式, 每题结果列表)`
        每题结果包含：index, machine, human(若有), final, mode
        """
        check = self.machine_checker or self.default_machine_check
        results: list[dict[str, Any]] = []

        # 1) 决定模式：默认 DUAL_5PCT，若抽检 < 98% → FULL_HUMAN
        mode = forced_mode or AuditMode.DUAL_DEFAULT

        for idx, item in enumerate(items):
            m = check(item)
            entry: dict[str, Any] = {
                "index": idx,
                "question_id": item.question_id,
                "machine": m,
                "mode": mode,
                "final": m.decision,
            }

            if mode == AuditMode.MACHINE_ONLY:
                results.append(entry)
                continue

            if mode == AuditMode.FULL_HUMAN or self._need_human_review(idx, human_auditor):
                if human_auditor is None:
                    entry["human"] = None
                    entry["final"] = AuditDecision.NEEDS_REVIEW
                else:
                    h = human_auditor.audit(item)
                    entry["human"] = h
                    # 人工优先级最高：reject 直接 reject
                    if h.decision == AuditDecision.REJECT:
                        entry["final"] = AuditDecision.REJECT
                    elif m.decision == AuditDecision.REJECT and h.decision != AuditDecision.PASS:
                        entry["final"] = AuditDecision.REJECT
                    else:
                        entry["final"] = AuditDecision.PASS
            results.append(entry)

        # 2) 抽检通过率 < 98% → 触发回退（仅在 DUAL_DEFAULT 下）
        if mode == AuditMode.DUAL_DEFAULT and human_auditor is not None:
            sampled = [e for e in results if "human" in e and e["human"] is not None]
            if sampled:
                pass_rate = sum(1 for e in sampled if e["final"] == AuditDecision.PASS) / len(sampled)
                if pass_rate < self.pass_threshold:
                    # 升级为全量人工：重审剩余未抽到的题
                    new_results, _ = self._retry_full_human(items, human_auditor, already=sampled)
                    # 合并（人工覆盖 + 重审结果）
                    results = self._merge_retry(results, new_results)
                    mode = AuditMode.FULL_HUMAN
                    for e in results:
                        e["mode"] = mode

        return mode, results

    # --- 内部 ---
    def _need_human_review(self, idx: int, auditor: HumanAuditor | None) -> bool:
        if auditor is None:
            return False
        return self.rng.random() < self.sample_ratio

    def _retry_full_human(
        self,
        items: list[ExtractionResult],
        auditor: HumanAuditor,
        *,
        already: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], AuditMode]:
        new_results: list[dict[str, Any]] = []
        seen_idx = {e["index"] for e in already}
        for idx, item in enumerate(items):
            if idx in seen_idx:
                continue
            h = auditor.audit(item)
            entry: dict[str, Any] = {
                "index": idx,
                "question_id": item.question_id,
                "machine": None,
                "human": h,
                "final": h.decision,
                "mode": AuditMode.FULL_HUMAN,
            }
            new_results.append(entry)
        return new_results, AuditMode.FULL_HUMAN

    def _merge_retry(
        self,
        original: list[dict[str, Any]],
        retry: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        retry_map = {e["index"]: e for e in retry}
        merged: list[dict[str, Any]] = []
        for e in original:
            if e["index"] in retry_map and e.get("human") is not None:
                # 保留原人工结果
                merged.append(e)
            elif e["index"] in retry_map:
                merged.append(retry_map[e["index"]])
            else:
                merged.append(e)
        return merged
