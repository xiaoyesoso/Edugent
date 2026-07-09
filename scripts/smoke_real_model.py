"""真模型端到端冒烟：跑通 QuestionParser → KG → Tutor 三个 Sub Agent。"""
import asyncio

from classmind.runtime.llm import create_chat_model
from classmind.sub_agents.question_parser import QuestionParserSubAgent
from classmind.sub_agents.knowledge_graph import KnowledgeGraphSubAgent
from classmind.sub_agents.tutor import TutorSubAgent
from classmind.core_loop.modules import Context, Trace


async def main() -> None:
    model = create_chat_model()
    print("LLM:", type(model).__name__, model.model)

    question = "解方程 2x + 5 = 15"
    ctx = Context(
        user_input=question,
        scenario="self_study",
        trace=Trace(
            trace_id="smoke-001",
            scenario="self_study",
            user_id="student-001",
            started_at=0.0,
        ),
    )

    for agent in (
        QuestionParserSubAgent(model),
        KnowledgeGraphSubAgent(model),
        TutorSubAgent(model),
    ):
        r = await agent.run(ctx)
        print(f"[{agent.name}] success={r.success} error={r.error}")

    print("---PARSED---")
    print(ctx.shared_state.get("parsed_question"))
    print("---KG---")
    print(ctx.shared_state.get("kg"))
    print("---TUTOR---")
    print(ctx.shared_state.get("tutor_output"))


asyncio.run(main())
