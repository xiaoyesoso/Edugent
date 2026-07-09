"""Minimal runnable demo for agentscope 2.0 Tool / Toolkit usage."""
import asyncio
from typing import Any

import agentscope
from agentscope.tool import (
    ToolBase,
    Toolkit,
    FunctionTool,
    ToolChunk,
    ParamsBase,
)
from agentscope.permission import (
    PermissionContext,
    PermissionDecision,
    PermissionBehavior,
    PermissionMode,
    PermissionRule,
)
from agentscope.message import TextBlock, ToolResultState, ToolCallBlock


# ============================================================
# 1. Define a Tool by inheriting ToolBase
# ============================================================
class GreetingTool(ToolBase):
    """A minimal read-only tool."""

    name: str = "greet"
    description: str = "Greet a user by name."
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "The user's name.",
            },
            "tone": {
                "type": "string",
                "description": "Either 'formal' or 'casual'.",
                "enum": ["formal", "casual"],
                "default": "casual",
            },
        },
        "required": ["name"],
    }
    is_read_only: bool = True
    is_concurrency_safe: bool = True
    is_external_tool: bool = False
    is_state_injected: bool = False

    async def check_permissions(
        self,
        tool_input: dict[str, Any],
        context: PermissionContext,
    ) -> PermissionDecision:
        # Read-only tool: allow by default
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Greeting is read-only.",
        )

    async def call(self, name: str, tone: str = "casual") -> ToolChunk:
        if tone == "formal":
            text = f"Good day, {name}. Welcome."
        else:
            text = f"Hey {name}, nice to see you!"
        return ToolChunk(
            content=[TextBlock(text=text)],
            state=ToolResultState.RUNNING,
            is_last=True,
        )


# ============================================================
# 2. Define a Tool via FunctionTool adapter (function + docstring)
# ============================================================
def add_numbers(a: int, b: int) -> int:
    """Add two integers.

    Args:
        a: The first integer.
        b: The second integer.

    Returns:
        The sum of a and b.
    """
    return a + b


# ============================================================
# 3. Optional: typed params with ParamsBase (removes "title" noise)
# ============================================================
class MultiplyParams(ParamsBase):
    """Input schema for multiply tool."""

    x: float
    y: float


class MultiplyTool(ToolBase):
    name: str = "multiply"
    description: str = "Multiply two numbers."
    input_schema: dict[str, Any] = MultiplyParams.model_json_schema()
    is_read_only: bool = True
    is_concurrency_safe: bool = True

    async def check_permissions(
        self,
        tool_input: dict[str, Any],
        context: PermissionContext,
    ) -> PermissionDecision:
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Multiplication is read-only.",
        )

    async def call(self, x: float, y: float) -> ToolChunk:
        return ToolChunk(
            content=[TextBlock(text=str(x * y))],
            state=ToolResultState.RUNNING,
            is_last=True,
        )


async def main() -> None:
    print(f"agentscope version: {agentscope.__version__}")

    # --------------------------------------------------------
    # 4. Register tools into a Toolkit
    # --------------------------------------------------------
    toolkit = Toolkit(
        tools=[
            GreetingTool(),
            FunctionTool(add_numbers),
            MultiplyTool(),
        ],
    )

    # --------------------------------------------------------
    # 5. Get tool schemas (sent to LLM by Agent)
    # --------------------------------------------------------
    schemas = await toolkit.get_tool_schemas()
    print("\n--- Tool schemas ---")
    for s in schemas:
        print(f"name={s['function']['name']}")
        print(f"  params={s['function']['parameters']}")

    # --------------------------------------------------------
    # 6. Direct tool invocation
    # --------------------------------------------------------
    print("\n--- Direct tool calls ---")

    # Direct call through ToolBase instance
    greet_tool = GreetingTool()
    chunk = await greet_tool(name="Alice", tone="formal")
    print("greet:", chunk.content[0].text)

    # Direct call through Toolkit.call_tool (mimics Agent execution)
    tc = ToolCallBlock(
        id="tc-1", name="add_numbers", input='{"a": 3, "b": 5}',
    )
    async for item in toolkit.call_tool(tc, agentscope.state.AgentState()):
        if isinstance(item, ToolChunk):
            print("add_numbers chunk:", item.content[0].text)

    tc2 = ToolCallBlock(
        id="tc-2", name="multiply", input='{"x": 2.5, "y": 4}',
    )
    async for item in toolkit.call_tool(tc2, agentscope.state.AgentState()):
        if isinstance(item, ToolChunk):
            print("multiply chunk:", item.content[0].text)

    # --------------------------------------------------------
    # 7. Agent accepts toolkit via the toolkit parameter
    #    (No real LLM call below; just shows construction.)
    # --------------------------------------------------------
    print("\n--- Agent construction ---")
    from agentscope.model import OpenAIChatModel
    from agentscope.credential import OpenAICredential
    from agentscope.agent import Agent

    model = OpenAIChatModel(
        credential=OpenAICredential(api_key="sk-fake"),
        model="gpt-4o-mini",
        stream=False,
    )
    agent = Agent(
        name="demo_agent",
        system_prompt="You are a helpful assistant.",
        model=model,
        toolkit=toolkit,
    )
    print(f"Agent '{agent.name}' has toolkit with groups: "
          f"{[g.name for g in agent.toolkit.tool_groups]}")


if __name__ == "__main__":
    asyncio.run(main())
