from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

PROMPT_DIR = Path(__file__).parent / "prompts"

_env = Environment(
    loader=FileSystemLoader(str(PROMPT_DIR)),
    autoescape=select_autoescape([]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def load_prompt(template_name: str, **vars: object) -> str:
    """加载 Jinja2 模板并渲染。

    Args:
        template_name: 模板名（不含 .j2 后缀），如 "tutor_explanation"
        **vars: 模板变量

    Returns:
        渲染后的 prompt 字符串
    """
    template = _env.get_template(f"{template_name}.j2")
    return template.render(**vars)
