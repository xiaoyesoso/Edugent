"""agentscope 2.0 Msg 适配工具。

Sub Agent 内部使用 dict 风格消息以便业务层易于理解；调用真实 LLM 前统一转换为
agentscope 的 `Msg` 对象（含 TextBlock），避免 DashScope / OpenAI formatter 报错。

也提供 `extract_text(response)` 反向提取响应文本（mock 与 ChatResponse 兼容）。
"""
from __future__ import annotations

from typing import Any

try:
    from agentscope.message import Msg, TextBlock  # type: ignore
    _HAS_AGENTSCOPE = True
except Exception:  # noqa: BLE001
    _HAS_AGENTSCOPE = False


def to_msg(item: Any) -> Any:
    """dict | str | Msg → agentscope Msg（带 TextBlock）。

    - 已是 Msg：原样返回
    - dict：按 role / content 构造
    - str：当作 user 消息
    - 其它：尝试从 .content / .role 取值
    """
    if _HAS_AGENTSCOPE and isinstance(item, Msg):
        return item

    if isinstance(item, str):
        if _HAS_AGENTSCOPE:
            return Msg(name="user", role="user", content=[TextBlock(type="text", text=item)])
        return {"role": "user", "content": item}

    if isinstance(item, dict):
        role = item.get("role") or "user"
        content = item.get("content") or ""
        name = item.get("name") or role
        if _HAS_AGENTSCOPE:
            return Msg(name=name, role=role, content=[TextBlock(type="text", text=str(content))])
        return {"role": role, "content": content}

    role = getattr(item, "role", None) or "user"
    content = getattr(item, "content", None) or ""
    if isinstance(content, list):
        # 已经是 TextBlock 列表
        if _HAS_AGENTSCOPE:
            return Msg(name=role, role=role, content=content)
    if _HAS_AGENTSCOPE:
        return Msg(name=role, role=role, content=[TextBlock(type="text", text=str(content))])
    return {"role": role, "content": str(content)}


def normalize_messages(messages: list[Any]) -> list[Any]:
    """批量转换。"""
    return [to_msg(m) for m in list(messages)]


def extract_text(response: Any) -> str:
    """从 ChatResponse / dict / Msg 提取纯文本（兼容 mock）。"""
    if response is None:
        return ""
    if isinstance(response, str):
        return response
    if isinstance(response, dict):
        return response.get("text") or response.get("content") or ""

    # agentscope ChatResponse / Msg
    text = getattr(response, "text", None)
    if text:
        return str(text)

    content = getattr(response, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for blk in content:
            if isinstance(blk, dict):
                if blk.get("type") in (None, "text"):
                    out.append(blk.get("text", ""))
            else:
                out.append(getattr(blk, "text", "") or "")
        return "".join(out)

    return str(response)


def is_agentscope_available() -> bool:
    return _HAS_AGENTSCOPE
