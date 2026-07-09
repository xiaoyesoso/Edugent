from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncGenerator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from classmind.runtime.agent_factory import create_agent, has_api_key
from classmind.web.settings import get_settings
from classmind.web.trace import get_request_trace_id

logger = logging.getLogger(__name__)

router = APIRouter()


class InvokeRequest(BaseModel):
    task: str
    scenario: str = "self_study"


def _fake_invoke_result(task: str, scenario: str, trace_id: str) -> dict[str, Any]:
    """fake 模式预置返回：Planning + 解题结果。"""
    return {
        "success": True,
        "trace_id": trace_id,
        "planning": ["question_parser", "knowledge_graph", "tutor"],
        "result": {
            "parsed_question": {
                "knowledge_points": ["一元一次方程"],
                "difficulty": "基础",
            },
            "kg": {
                "related_concepts": ["等式性质", "移项", "合并同类项"],
                "prerequisites": ["整式运算"],
            },
            "tutor_output": {
                "pushed": [{"type": "similar", "content": "解方程 3x - 7 = 8"}],
                "explanation": {
                    "explanation": (
                        "将方程 2x + 5 = 13 两边减去 5，得 2x = 8，"
                        "再两边除以 2，得 x = 4。"
                    ),
                },
            },
        },
    }


def _should_use_real_agent() -> bool:
    """是否应使用真实 Agent（非 fake 模式且 API Key 已配置）。"""
    settings = get_settings()
    return not settings.fake_mode and has_api_key()


async def _real_agent_invoke(
    task: str, scenario: str, trace_id: str
) -> dict[str, Any]:
    """调用 AgentScope 2.0 Agent 进行真实推理。"""
    from agentscope.message import Msg, TextBlock

    agent = create_agent(scenario=scenario)
    if agent is None:
        raise RuntimeError("无法创建 Agent（API Key 未配置）")

    msg = Msg(name="user", content=[TextBlock(text=task)], role="user")
    result = await agent.reply(msg)
    content = result.get_text_content()
    if not isinstance(content, str):
        content = str(content)
    return {
        "success": True,
        "trace_id": trace_id,
        "result": content,
    }


@router.post("/invoke")
async def invoke(body: InvokeRequest, request: Request):
    trace_id = get_request_trace_id(request)
    if not _should_use_real_agent():
        return _fake_invoke_result(body.task, body.scenario, trace_id)
    try:
        return await _real_agent_invoke(body.task, body.scenario, trace_id)
    except Exception as exc:
        logger.warning("真实 Agent 调用失败，回退到 fake 模式: %s", exc)
        return _fake_invoke_result(body.task, body.scenario, trace_id)


async def _fake_stream_generator(
    task: str, scenario: str, trace_id: str
) -> AsyncGenerator[str, None]:
    """SSE 流：restate -> thinking -> steps -> answer -> review。"""
    segments = [
        ("restate", f"题目重述：{task}"),
        ("thinking", "分析思路：这是一道一元一次方程，需要通过移项和化简求解。"),
        (
            "steps",
            "解题步骤：\n1. 移项：2x = 13 - 5\n2. 化简：2x = 8\n3. 求解：x = 4",
        ),
        ("answer", "最终答案：x = 4"),
        ("review", "复盘：本题考查一元一次方程的解法，关键在于正确移项和化简。"),
    ]
    for step, content in segments:
        data = json.dumps(
            {"step": step, "content": content, "trace_id": trace_id},
            ensure_ascii=False,
        )
        yield f"data: {data}\n\n"
        await asyncio.sleep(0.3)


async def _real_agent_stream_generator(
    task: str, scenario: str, trace_id: str
) -> AsyncGenerator[str, None]:
    """调用 AgentScope 2.0 Agent 流式推理，转为 SSE。

    将模型返回的每个 token 聚合成连续文本流（type=delta），避免前端把每个
    token 渲染成独立 step；流结束时发送 type=done，便于前端确定收尾。
    """
    from agentscope.event import TextBlockDeltaEvent
    from agentscope.message import Msg, TextBlock

    agent = create_agent(scenario=scenario)
    if agent is None:
        raise RuntimeError("无法创建 Agent（API Key 未配置）")

    msg = Msg(name="user", content=[TextBlock(text=task)], role="user")

    buffer = ""
    last_flush = asyncio.get_event_loop().time()
    flush_interval = 0.05  # 50ms
    min_chars = 2  # 至少累积 2 个字符再发送，降低事件频率

    async for chunk in agent.reply_stream(msg):
        if isinstance(chunk, TextBlockDeltaEvent):
            buffer += chunk.delta
            now = asyncio.get_event_loop().time()
            if buffer and (
                len(buffer) >= min_chars or now - last_flush >= flush_interval
            ):
                data = json.dumps(
                    {"type": "delta", "content": buffer, "trace_id": trace_id},
                    ensure_ascii=False,
                )
                yield f"data: {data}\n\n"
                buffer = ""
                last_flush = now

    if buffer:
        data = json.dumps(
            {"type": "delta", "content": buffer, "trace_id": trace_id},
            ensure_ascii=False,
        )
        yield f"data: {data}\n\n"

    data = json.dumps(
        {"type": "done", "trace_id": trace_id},
        ensure_ascii=False,
    )
    yield f"data: {data}\n\n"


async def _stream_generator(
    task: str, scenario: str, trace_id: str
) -> AsyncGenerator[str, None]:
    """SSE 流：优先真实 Agent，失败回退 fake。"""
    if not _should_use_real_agent():
        async for chunk in _fake_stream_generator(task, scenario, trace_id):
            yield chunk
        return
    try:
        async for chunk in _real_agent_stream_generator(
            task, scenario, trace_id
        ):
            yield chunk
    except Exception as exc:
        logger.warning("真实 Agent 流式调用失败，回退到 fake 流: %s", exc)
        async for chunk in _fake_stream_generator(task, scenario, trace_id):
            yield chunk


@router.post("/invoke/stream")
async def invoke_stream(body: InvokeRequest, request: Request):
    trace_id = get_request_trace_id(request)
    return StreamingResponse(
        _stream_generator(body.task, body.scenario, trace_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
