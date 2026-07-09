"""初始化示例数据，便于演示 Agent 的 DB 查询/工具调用能力。"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from classmind.db.connection import get_db


def _hash_password(password: str) -> str:
    """使用 SHA-256 + 固定盐对密码进行哈希。

    注意：这是 demo 阶段的简化实现，生产环境应使用 bcrypt / argon2。
    当前使用 hashlib 是为了避免 passlib+bcrypt 在某些 Docker 环境下因底层库
    兼容性问题导致启动失败。
    """
    salt = "deepagents-demo-salt"
    return hashlib.sha256((password + salt).encode()).hexdigest()


_SAMPLE_USERS: list[dict[str, Any]] = [
    {"username": "student_001", "password": "123456", "role": "student"},
    {"username": "teacher_001", "password": "123456", "role": "teacher"},
]

_QUEST_TEMPLATES: list[dict[str, Any]] = [
    {
        "knowledge_point": "一元一次方程",
        "subject": "数学",
        "grade": "初中",
        "goals": [
            "理解一元一次方程的定义",
            "掌握移项、合并同类项的解法",
            "能独立解简单的一元一次方程",
        ],
        "tasks": [
            {
                "id": "diagnose",
                "title": "前置诊断",
                "description": "通过 2 道小题检测你对等式性质和解方程的掌握情况。",
                "action": "agent.chat",
                "default_prompt": "请对我进行一元一次方程的前置诊断，出 2 道小题并判断我是否掌握。",
            },
            {
                "id": "explain",
                "title": "知识讲解",
                "description": "Agent 讲解一元一次方程的定义和解法，并用 LaTeX 写出公式。",
                "action": "agent.tool:knowledge_query",
                "default_prompt": "请调用 knowledge_query 工具查询「一元一次方程」的知识点，然后帮我讲解定义和解法。",
            },
            {
                "id": "practice",
                "title": "同步练习",
                "description": "从题库推荐 3 道基础难度的练习题。",
                "action": "agent.tool:question_bank_search",
                "default_prompt": "请调用 question_bank_search 工具查询关于「一元一次方程」的基础难度题目，推荐 3 道。",
            },
            {
                "id": "challenge",
                "title": "挑战闯关",
                "description": "完成 1 道综合应用题，检验是否真正掌握。",
                "action": "agent.chat",
                "default_prompt": "请出一道一元一次方程的综合应用题，我做完后你帮我批改。",
            },
        ],
        "rewards": ["经验值 +30", "能量 +10", "徽章：方程小能手"],
        "agent_hint": "嗨！我是你的 AI 学伴，准备好一起攻克一元一次方程了吗？点击「求助 Agent」开始吧！",
    },
    {
        "knowledge_point": "一元二次方程",
        "subject": "数学",
        "grade": "初中",
        "goals": [
            "理解一元二次方程的定义和标准形式",
            "掌握因式分解法和求根公式",
            "能判断一元二次方程根的情况",
        ],
        "tasks": [
            {
                "id": "diagnose",
                "title": "前置诊断",
                "description": "检测你对一元一次方程和因式分解的掌握情况。",
                "action": "agent.chat",
                "default_prompt": "请对我进行一元二次方程的前置诊断，重点考察一元一次方程和因式分解基础。",
            },
            {
                "id": "explain",
                "title": "知识讲解",
                "description": "Agent 讲解一元二次方程的定义、判别式和求根公式。",
                "action": "agent.tool:knowledge_query",
                "default_prompt": "请调用 knowledge_query 工具查询「一元二次方程」的知识点，然后帮我讲解定义、判别式和求根公式。",
            },
            {
                "id": "practice",
                "title": "同步练习",
                "description": "推荐 3 道中等难度的练习题。",
                "action": "agent.tool:question_bank_search",
                "default_prompt": "请调用 question_bank_search 工具查询关于「一元二次方程」的中等难度题目，推荐 3 道。",
            },
            {
                "id": "challenge",
                "title": "挑战闯关",
                "description": "完成 1 道含参数的综合题。",
                "action": "agent.chat",
                "default_prompt": "请出一道一元二次方程含参数的综合题，我做完后你帮我批改。",
            },
        ],
        "rewards": ["经验值 +50", "能量 +15", "徽章：二次方程通关者"],
        "agent_hint": "一元二次方程是初中代数的重要关卡，我会陪你一步步掌握它！",
    },
    {
        "knowledge_point": "二次函数",
        "subject": "数学",
        "grade": "初中",
        "goals": [
            "理解二次函数的定义和图像特征",
            "掌握顶点、对称轴、开口方向的判断",
            "能用配方法解决最值问题",
        ],
        "tasks": [
            {
                "id": "diagnose",
                "title": "前置诊断",
                "description": "检测你对一次函数和配方法的掌握情况。",
                "action": "agent.chat",
                "default_prompt": "请对我进行二次函数的前置诊断，重点考察一次函数图像和配方法。",
            },
            {
                "id": "explain",
                "title": "知识讲解",
                "description": "Agent 讲解二次函数的图像、顶点和对称轴。",
                "action": "agent.tool:knowledge_query",
                "default_prompt": "请调用 knowledge_query 工具查询「二次函数」的知识点，然后帮我讲解图像、顶点和对称轴。",
            },
            {
                "id": "practice",
                "title": "同步练习",
                "description": "推荐 3 道中等难度的练习题。",
                "action": "agent.tool:question_bank_search",
                "default_prompt": "请调用 question_bank_search 工具查询关于「二次函数」的中等难度题目，推荐 3 道。",
            },
            {
                "id": "visualize",
                "title": "图像绘制",
                "description": "用 Python 工具画出二次函数图像。",
                "action": "agent.tool:python_execute",
                "default_prompt": "请调用 python_execute 工具画出 y = x² - 4x + 3 的函数图像，并标出顶点和与 x 轴交点。",
            },
            {
                "id": "challenge",
                "title": "挑战闯关",
                "description": "完成 1 道二次函数与一元二次方程综合题。",
                "action": "agent.chat",
                "default_prompt": "请出一道二次函数与一元二次方程综合的应用题，我做完后你帮我批改。",
            },
        ],
        "rewards": ["经验值 +70", "能量 +20", "徽章：函数绘图大师"],
        "agent_hint": "二次函数是函数学习的高地，我们一起把图像和性质都拿下！",
    },
]

_KNOWLEDGE_POINTS: list[dict[str, Any]] = [
    {
        "name": "一元一次方程",
        "subject": "数学",
        "grade": "初中",
        "definition": "只含有一个未知数，并且未知数的次数是 1 的整式方程。",
        "prerequisites": [],
        "related": ["一元二次方程"],
        "difficulty": "基础",
    },
    {
        "name": "一元二次方程",
        "subject": "数学",
        "grade": "初中",
        "definition": "只含有一个未知数，并且未知数的最高次数是 2 的整式方程。",
        "prerequisites": ["一元一次方程"],
        "related": ["二次函数"],
        "difficulty": "中等",
    },
    {
        "name": "二次函数",
        "subject": "数学",
        "grade": "初中",
        "definition": "形如 y = ax² + bx + c（a ≠ 0）的函数。",
        "prerequisites": ["一元二次方程"],
        "related": ["一元二次方程"],
        "difficulty": "较难",
    },
]

_QUESTIONS: list[dict[str, Any]] = [
    {
        "stem": "解方程：2x + 5 = 13",
        "answer": "x = 4",
        "analysis": "移项得 2x = 8，系数化为 1 得 x = 4。",
        "difficulty": "基础",
        "question_type": "计算题",
        "knowledge_points": ["一元一次方程"],
    },
    {
        "stem": "已知二次函数 y = x² - 4x + 3，求其顶点坐标。",
        "answer": "(2, -1)",
        "analysis": "配方得 y = (x - 2)² - 1，所以顶点为 (2, -1)。",
        "difficulty": "中等",
        "question_type": "计算题",
        "knowledge_points": ["二次函数"],
    },
    {
        "stem": "解方程 x² - 5x + 6 = 0",
        "answer": "x₁ = 2, x₂ = 3",
        "analysis": "因式分解得 (x - 2)(x - 3) = 0。",
        "difficulty": "中等",
        "question_type": "计算题",
        "knowledge_points": ["一元二次方程"],
    },
]

_STUDENT_PROFILES: list[dict[str, Any]] = [
    {
        "user_id": "student_001",
        "grade": "初中",
        "weak_points": ["一元二次方程", "二次函数"],
        "recent_wrongs": [],
        "mastery": {"一元一次方程": 0.9, "一元二次方程": 0.5, "二次函数": 0.4},
    },
]

_CLASS_PROFILES: list[dict[str, Any]] = [
    {
        "class_id": "class_001",
        "grade": "初中",
        "subject": "数学",
        "avg_score": 70,
        "weak_points": ["一元二次方程", "二次函数"],
        "common_mistakes": ["配方符号错误", "忽略判别式"],
    },
]


def seed_data() -> None:
    """向 SQLite 中插入示例数据。"""
    conn = get_db()
    try:
        for kp in _KNOWLEDGE_POINTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO knowledge_points
                (name, subject, grade, definition, prerequisites, related, difficulty)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    kp["name"],
                    kp["subject"],
                    kp["grade"],
                    kp["definition"],
                    json.dumps(kp["prerequisites"], ensure_ascii=False),
                    json.dumps(kp["related"], ensure_ascii=False),
                    kp["difficulty"],
                ),
            )

        for q in _QUESTIONS:
            conn.execute(
                """
                INSERT OR IGNORE INTO questions
                (stem, answer, analysis, difficulty, question_type, knowledge_points, subject, grade)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    q["stem"],
                    q["answer"],
                    q["analysis"],
                    q["difficulty"],
                    q["question_type"],
                    json.dumps(q["knowledge_points"], ensure_ascii=False),
                    "数学",
                    "初中",
                ),
            )

        for sp in _STUDENT_PROFILES:
            conn.execute(
                """
                INSERT OR IGNORE INTO student_profiles
                (user_id, grade, weak_points, recent_wrongs, mastery)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    sp["user_id"],
                    sp["grade"],
                    json.dumps(sp["weak_points"], ensure_ascii=False),
                    json.dumps(sp["recent_wrongs"], ensure_ascii=False),
                    json.dumps(sp["mastery"], ensure_ascii=False),
                ),
            )

        for cp in _CLASS_PROFILES:
            conn.execute(
                """
                INSERT OR IGNORE INTO class_profiles
                (class_id, grade, subject, avg_score, weak_points, common_mistakes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    cp["class_id"],
                    cp["grade"],
                    cp["subject"],
                    cp["avg_score"],
                    json.dumps(cp["weak_points"], ensure_ascii=False),
                    json.dumps(cp["common_mistakes"], ensure_ascii=False),
                ),
            )

        for qt in _QUEST_TEMPLATES:
            conn.execute(
                """
                INSERT OR IGNORE INTO quest_templates
                (knowledge_point, subject, grade, goals, tasks, rewards, agent_hint)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    qt["knowledge_point"],
                    qt["subject"],
                    qt["grade"],
                    json.dumps(qt["goals"], ensure_ascii=False),
                    json.dumps(qt["tasks"], ensure_ascii=False),
                    json.dumps(qt["rewards"], ensure_ascii=False),
                    qt["agent_hint"],
                ),
            )

        for u in _SAMPLE_USERS:
            conn.execute(
                """
                INSERT OR IGNORE INTO users
                (username, password_hash, role, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    u["username"],
                    _hash_password(u["password"]),
                    u["role"],
                    time.time(),
                ),
            )

        conn.commit()
    finally:
        conn.close()
