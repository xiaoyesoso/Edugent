"""AgentScope 2.0 Agent 工厂 - SiliconFlow（OpenAI 兼容）端点。

职责：
- 提供统一的 Agent / Model 创建接口，业务代码不直接 import agentscope。
- 从 .env 读取 SILICONFLOW_API_KEY 等配置。
- 根据 scenario（self_study / teacher_prep / generic）切换 system_prompt 与 Toolkit。
- 自动初始化 SQLite 垂类数据资产并灌入示例数据。
- 无 API Key 时返回 None（调用方自行 fallback 到 fake 模式）。
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from agentscope.agent import Agent, ReActConfig
from agentscope.model import OpenAIChatModel
from agentscope.credential import OpenAICredential
from agentscope.tool import Toolkit

# 加载 .env（相对于本文件向上 4 级到项目根目录）
_env_path = Path(__file__).parent.parent.parent.parent / ".env"
load_dotenv(_env_path)


def get_api_key() -> str:
    """读取 SiliconFlow API Key，空字符串表示未配置。"""
    return os.environ.get("SILICONFLOW_API_KEY", "")


def has_api_key() -> bool:
    """是否配置了有效的 API Key。"""
    return bool(get_api_key().strip())


def create_model() -> OpenAIChatModel | None:
    """创建 SiliconFlow（OpenAI 兼容）ChatModel。

    无 API Key 时返回 None，调用方应 fallback 到 fake 模式。
    """
    api_key = get_api_key()
    if not api_key.strip():
        return None
    base_url = os.environ.get(
        "SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1"
    )
    model_name = os.environ.get(
        "SILICONFLOW_MODEL", "moonshotai/Kimi-K2.7-Code"
    )
    return OpenAIChatModel(
        credential=OpenAICredential(api_key=api_key, base_url=base_url),
        model=model_name,
        stream=True,
    )


def _system_prompt_for_scenario(scenario: str) -> str:
    """根据场景返回对应的 system prompt。"""
    tool_intro = (
        "你可以使用以下工具来回答用户问题：\n"
        "- knowledge_query：按名称/关键词查询知识点定义、前置知识、相关概念。\n"
        "- question_bank_search：按知识点+难度查询题库题目。\n"
        "- python_execute：在受限沙箱中执行 Python 代码，用于计算或可视化。\n"
        "- student_profile_query：查询学生薄弱点、最近错题、掌握度（学生场景）。\n"
        "- class_profile_query：查询班级平均分、薄弱点、共性错误（教师场景）。\n"
        "- memory_read / memory_write：读取/写入跨会话记忆。\n"
        "涉及数学公式时请使用 LaTeX 格式：行内公式用 $...$，独立公式用 $$...$$。\n"
    )
    if scenario == "teacher_prep":
        return (
            "你是一位专业的教学备课助手，熟悉 K12 各学科课程标准与教学设计。\n"
            "请帮助教师完成备课相关任务：提取教学重难点、推荐教材配图、"
            "结构化题目设计、班级学情画像分析、分层练习生成等。\n"
            "回答应条理清晰、贴合课堂实际。\n" + tool_intro
        )
    if scenario == "self_study":
        return (
            "你是一个面向 K12 学生的 AI 学习助手，擅长讲解数学、物理、化学等学科知识。\n"
            "请用清晰、准确、循序渐进的方式回答学生的问题，注重启发式引导。\n"
            "遇到具体知识点或需要推荐练习时，优先调用工具查询数据库，不要编造。\n"
            + tool_intro
        )
    return (
        "你是一个教育场景的 AI 助手，擅长讲解数学、物理、化学等学科知识。\n"
        "请用清晰、准确、循序渐进的方式回答用户的问题。\n" + tool_intro
    )


def _create_toolkit(scenario: str) -> Toolkit:
    """根据场景创建 Toolkit。"""
    from classmind.tools import (
        KnowledgeQueryTool,
        QuestionBankTool,
        PythonExecuteTool,
        StudentProfileTool,
        ClassProfileTool,
        MemoryReadTool,
        MemoryWriteTool,
    )

    tools: list[object] = [
        KnowledgeQueryTool(),
        QuestionBankTool(),
        PythonExecuteTool(),
        MemoryReadTool(),
        MemoryWriteTool(),
    ]
    if scenario == "self_study":
        tools.append(StudentProfileTool())
    elif scenario == "teacher_prep":
        tools.append(ClassProfileTool())
    return Toolkit(tools=tools)


def _ensure_db() -> None:
    """确保 SQLite 库表与示例数据已就绪。"""
    try:
        from classmind.db import init_db, seed_data
        init_db()
        seed_data()
    except Exception:
        # 数据层失败不应阻塞 Agent 创建，仅记录
        import logging
        logging.getLogger(__name__).warning("初始化垂类数据资产失败", exc_info=True)


def create_agent(
    name: str = "DeepAgents",
    scenario: str = "self_study",
    system_prompt: str | None = None,
    toolkit: Toolkit | None = None,
    max_iters: int = 10,
) -> Agent | None:
    """创建 AgentScope 2.0 Agent。

    - 默认根据 scenario 选择对应的 system_prompt 与 Toolkit。
    - 若显式传入 system_prompt/toolkit，则优先使用。
    - 无 API Key 时返回 None，调用方应 fallback 到 fake 模式。
    """
    _ensure_db()
    model = create_model()
    if model is None:
        return None
    return Agent(
        name=name,
        system_prompt=system_prompt or _system_prompt_for_scenario(scenario),
        model=model,
        toolkit=toolkit or _create_toolkit(scenario),
        react_config=ReActConfig(max_iters=max_iters),
    )
