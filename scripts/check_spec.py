"""Spec 评审 Checklist 脚本（PRD §9.4）。

输入一个 spec.md 文件路径，解析结构化段落，逐条检查 7 项：

1. schema_completeness   — 输入 / 输出 Schema 是否完整
2. trigger_clarity        — 触发条件是否明确
3. success_quantifiable   — 成功标准是否可量化
4. failure_handling       — 失败处理与降级策略
5. safety_constraints     — 安全 / 合规 / 客观性约束
6. performance_constraints — 性能与成本约束
7. test_cases             — 是否已拆分测试用例

输出 JSON::

    {"passed": bool, "checks": [{"name": str, "passed": bool, "detail": str}]}

用法::

    python scripts/check_spec.py path/to/spec.md
    python scripts/check_spec.py path/to/spec.md --quiet   # 只输出 JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 配置：每个 check 对应的 markdown 段落标题关键词（小写匹配）
# ---------------------------------------------------------------------------
_SECTION_KEYWORDS: dict[str, list[str]] = {
    "input_schema": ["输入 schema", "输入schema", "输入", "input schema", "input"],
    "output_schema": ["输出 schema", "输出schema", "输出", "output schema", "output"],
    "trigger": ["触发条件", "trigger"],
    "success": ["成功标准", "success criteria", "success"],
    "failure": ["失败处理", "失败", "failure handling", "failure", "降级"],
    "safety": ["安全约束", "安全", "safety", "合规", "客观性"],
    "performance": ["性能约束", "性能", "performance", "成本"],
    "test_cases": ["测试用例", "test case", "test", "scenario", "用例"],
}

# 可量化指标的特征：数字 / 百分比 / >= / > / ≤ / < / ms / s / token
_QUANT_RE = re.compile(r"(\d+%|\d+\.?\d*|>=|<=|>|<|≥|≤|ms|token|秒|次)", re.IGNORECASE)


def _parse_sections(content: str) -> dict[str, str]:
    """把 markdown 按 ``##`` / ``###`` 标题切成 {标题: 正文} 字典。

    匹配时标题转小写并去除前后空白。
    """
    sections: dict[str, str] = {}
    # 匹配 # 到 ###### 的标题行
    lines = content.splitlines()
    current_title: str | None = None
    current_body: list[str] = []

    for line in lines:
        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m:
            # 保存上一个 section
            if current_title is not None:
                sections[current_title] = "\n".join(current_body).strip()
            current_title = m.group(2).strip().lower()
            current_body = []
        elif current_title is not None:
            current_body.append(line)

    # 收尾
    if current_title is not None:
        sections[current_title] = "\n".join(current_body).strip()

    return sections


def _find_section(sections: dict[str, str], keywords: list[str]) -> str | None:
    """在 sections 中按关键词模糊匹配，返回第一个命中的正文。"""
    for title, body in sections.items():
        for kw in keywords:
            if kw in title:
                return body
    return None


def _has_content(text: str | None) -> bool:
    """判断段落正文是否有实质内容（去掉空行 / 纯空白）。"""
    if text is None:
        return False
    return bool(text.strip())


def run_checks(content: str) -> dict[str, Any]:
    """对 spec markdown 内容执行 7 项检查，返回结构化结果。"""
    sections = _parse_sections(content)

    checks: list[dict[str, Any]] = []

    # --- 1. schema_completeness ---
    input_body = _find_section(sections, _SECTION_KEYWORDS["input_schema"])
    output_body = _find_section(sections, _SECTION_KEYWORDS["output_schema"])
    missing_parts: list[str] = []
    if not _has_content(input_body):
        missing_parts.append("输入 Schema")
    if not _has_content(output_body):
        missing_parts.append("输出 Schema")
    checks.append({
        "name": "schema_completeness",
        "passed": len(missing_parts) == 0,
        "detail": "输入 / 输出 Schema 均完整" if not missing_parts
        else f"缺失: {', '.join(missing_parts)}",
    })

    # --- 2. trigger_clarity ---
    trigger_body = _find_section(sections, _SECTION_KEYWORDS["trigger"])
    checks.append({
        "name": "trigger_clarity",
        "passed": _has_content(trigger_body),
        "detail": "触发条件明确" if _has_content(trigger_body)
        else "未找到触发条件段落",
    })

    # --- 3. success_quantifiable ---
    success_body = _find_section(sections, _SECTION_KEYWORDS["success"])
    has_quant = bool(success_body and _QUANT_RE.search(success_body))
    checks.append({
        "name": "success_quantifiable",
        "passed": has_quant,
        "detail": "成功标准包含可量化指标" if has_quant
        else "成功标准缺失或未包含量化指标（数字 / 百分比 / >= 等）",
    })

    # --- 4. failure_handling ---
    failure_body = _find_section(sections, _SECTION_KEYWORDS["failure"])
    checks.append({
        "name": "failure_handling",
        "passed": _has_content(failure_body),
        "detail": "失败处理与降级策略完备" if _has_content(failure_body)
        else "未找到失败处理 / 降级策略段落",
    })

    # --- 5. safety_constraints ---
    safety_body = _find_section(sections, _SECTION_KEYWORDS["safety"])
    checks.append({
        "name": "safety_constraints",
        "passed": _has_content(safety_body),
        "detail": "安全 / 合规 / 客观性约束已列出" if _has_content(safety_body)
        else "未找到安全 / 合规约束段落",
    })

    # --- 6. performance_constraints ---
    perf_body = _find_section(sections, _SECTION_KEYWORDS["performance"])
    checks.append({
        "name": "performance_constraints",
        "passed": _has_content(perf_body),
        "detail": "性能与成本约束明确" if _has_content(perf_body)
        else "未找到性能 / 成本约束段落",
    })

    # --- 7. test_cases ---
    test_body = _find_section(sections, _SECTION_KEYWORDS["test_cases"])
    checks.append({
        "name": "test_cases",
        "passed": _has_content(test_body),
        "detail": "已拆分测试用例" if _has_content(test_body)
        else "未找到测试用例段落",
    })

    all_passed = all(c["passed"] for c in checks)
    return {"passed": all_passed, "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_spec",
        description="Spec 评审 Checklist（PRD §9.4）",
    )
    parser.add_argument("spec_path", type=Path, help="spec.md 文件路径")
    parser.add_argument("--quiet", action="store_true", help="只输出 JSON")
    args = parser.parse_args(argv)

    if not args.spec_path.exists():
        print(f"文件不存在: {args.spec_path}", file=sys.stderr)
        return 2

    content = args.spec_path.read_text(encoding="utf-8")
    result = run_checks(content)

    if not args.quiet:
        for chk in result["checks"]:
            status = "PASS" if chk["passed"] else "FAIL"
            print(f"  [{status}] {chk['name']}: {chk['detail']}")
        print()

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
