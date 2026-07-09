"""SDD Spec 生成器 CLI（PRD §9.3）。

用法::

    python -m classmind.sdd.generate --type agent --id agent://edu/diagnosis
    python -m classmind.sdd.generate --type tool --id tool://edu/search-question
    python -m classmind.sdd.generate --type orchestrator --id scenario://self-study/chapter-learning

根据 --type 选择 Jinja2 模板，渲染后写入 ``docs/specs/`` 目录。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from classmind.sdd.spec_models import AgentSpec, OrchestratorSpec, ToolSpec

# 模板目录 = 本文件同级 templates/
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

# 输出目录 = 项目根 / docs / specs
_OUTPUT_DIR = Path(__file__).resolve().parents[3] / "docs" / "specs"

# type -> (模板文件名, Spec 模型类, ID 字段名)
_TYPE_MAP: dict[str, tuple[str, type, str]] = {
    "agent": ("agent_spec.md.j2", AgentSpec, "agent_id"),
    "tool": ("tool_spec.md.j2", ToolSpec, "tool_id"),
    "orchestrator": ("orchestrator_spec.md.j2", OrchestratorSpec, "scenario_id"),
}


def _build_env() -> Environment:
    """构建 Jinja2 Environment，使用 FileSystemLoader 加载模板。"""
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _slugify(uri: str) -> str:
    """把 URI 转成文件名安全的 slug。

    ``agent://edu/push-question`` -> ``agent_edu_push-question``
    """
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", uri)


def generate(
    spec_type: str,
    spec_id: str,
    *,
    output_dir: Path | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> Path:
    """渲染 spec 模板并写入 markdown 文件，返回写入路径。

    Parameters
    ----------
    spec_type:
        ``"agent"`` / ``"tool"`` / ``"orchestrator"``
    spec_id:
        对应的 URI 标识
    output_dir:
        输出目录，默认 ``docs/specs/``
    extra_fields:
        额外字段覆盖（用于 CLI --field 或测试注入）
    """
    if spec_type not in _TYPE_MAP:
        raise ValueError(
            f"未知 spec 类型 {spec_type!r}，可选: {list(_TYPE_MAP)}",
        )

    template_name, model_cls, id_field = _TYPE_MAP[spec_type]

    # 组装字段：ID + 占位默认值 + extra 覆盖
    fields: dict[str, Any] = {
        id_field: spec_id,
    }
    # 按 model 字段填占位默认值
    for name, field_info in model_cls.model_fields.items():
        if name == id_field:
            continue
        if name in ("input_schema", "output_schema"):
            fields[name] = {"example_field": "str"}
        elif name == "execution_steps" or name == "error_codes":
            fields[name] = ["<待填充>"]
        elif name == "scenario":
            fields[name] = "self_study"
        elif name == "idempotent":
            fields[name] = False
        elif name == "timeout":
            fields[name] = 30
        elif name == "version":
            fields[name] = "v0.1.0"
        else:
            fields[name] = "<待填充>"

    if extra_fields:
        fields.update(extra_fields)

    # 用 Pydantic 模型校验（含 URI 格式校验）
    model = model_cls.model_validate(fields)
    render_ctx = model.model_dump()

    env = _build_env()
    template = env.get_template(template_name)
    content = template.render(**render_ctx)

    out_dir = output_dir or _OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{_slugify(spec_id)}.md"
    out_path = out_dir / filename
    out_path.write_text(content, encoding="utf-8")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="classmind.sdd.generate",
        description="生成 SDD Spec markdown 骨架（PRD §9.3）",
    )
    parser.add_argument(
        "--type",
        required=True,
        choices=list(_TYPE_MAP),
        help="spec 类型：agent / tool / orchestrator",
    )
    parser.add_argument(
        "--id",
        required=True,
        help="spec URI 标识，如 agent://edu/diagnosis",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="输出目录（默认 docs/specs/）",
    )
    parser.add_argument(
        "--field",
        action="append",
        default=[],
        help="额外字段覆盖，格式 key=json_value，可多次传入",
    )

    args = parser.parse_args(argv)

    extra: dict[str, Any] = {}
    for item in args.field:
        if "=" not in item:
            print(f"--field 格式错误，期望 key=json_value，got: {item!r}", file=sys.stderr)
            return 2
        key, raw = item.split("=", 1)
        try:
            extra[key] = json.loads(raw)
        except json.JSONDecodeError:
            extra[key] = raw

    try:
        out_path = generate(
            spec_type=args.type,
            spec_id=args.id,
            output_dir=args.output_dir,
            extra_fields=extra or None,
        )
    except Exception as e:  # noqa: BLE001
        print(f"生成失败: {e}", file=sys.stderr)
        return 1

    print(f"已生成 spec: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
