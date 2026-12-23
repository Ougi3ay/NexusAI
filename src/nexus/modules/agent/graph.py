from __future__ import annotations

import json
import uuid
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from nexus.modules.models.schemas import ChatTurn, CompletionRequest, ToolCall
from nexus.modules.models.service import ModelExecutionService
from nexus.modules.tools.registry import ToolRegistry
from nexus.modules.tools.service import ToolExecutionService


class AgentState(TypedDict):
    user_id: str
    run_id: str
    messages: list[dict[str, Any]]
    model_id: str | None
    model_identifier: str | None
    tool_names: list[str] | None
    auto_bind_tools: bool
    temperature: float
    max_tokens: int
    max_steps: int
    step_count: int
    pending_tool_calls: list[dict[str, Any]]
    last_output: str
    interrupt_payload: dict[str, Any] | None
    done: bool


def _turns_from_state(raw_messages: list[dict[str, Any]]) -> list[ChatTurn]:
    return [ChatTurn.model_validate(m) for m in raw_messages]


def _parse_args(raw_json: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_json or "{}")
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"_raw": raw_json}


def build_agent_graph(
    *,
    model_service: ModelExecutionService,
    tool_service: ToolExecutionService,
    tool_registry: ToolRegistry,
    checkpointer: Any,
) -> Any:
    """Compile the Nexus LangGraph agent with HITL approval interrupts."""

    async def call_model(state: AgentState) -> dict[str, Any]:
        user_id = uuid.UUID(state["user_id"])
        run_id = uuid.UUID(state["run_id"])
        req = CompletionRequest(
            model_id=uuid.UUID(state["model_id"]) if state["model_id"] else None,
            model_identifier=state["model_identifier"],
            messages=_turns_from_state(state["messages"]),
            temperature=state["temperature"],
            max_tokens=state["max_tokens"],
        )

        result = await model_service.complete(
            user_id,
            req,
            run_id=run_id,
            tool_names=state["tool_names"],
            auto_bind_tools=state["auto_bind_tools"],
        )

        assistant_turn = ChatTurn(
            role="assistant",
            content=result.content,
            tool_calls=result.tool_calls,
        )
        updated_messages = [*state["messages"], assistant_turn.model_dump(mode="json")]

        if not result.tool_calls:
            return {
                "messages": updated_messages,
                "pending_tool_calls": [],
                "last_output": result.content,
                "interrupt_payload": None,
                "done": True,
            }

        pending = [tc.model_dump(mode="json") for tc in result.tool_calls]
        return {
            "messages": updated_messages,
            "pending_tool_calls": pending,
            "last_output": result.content,
            "step_count": state["step_count"] + 1,
        }

    async def execute_tools(state: AgentState) -> dict[str, Any]:
        user_id = uuid.UUID(state["user_id"])
        run_id = uuid.UUID(state["run_id"])
        updated_messages = list(state["messages"])

        for raw_tc in state["pending_tool_calls"]:
            tc = ToolCall.model_validate(raw_tc)
            args = _parse_args(tc.arguments_json)

            try:
                registered = tool_registry.get(tc.name)
                requires_approval = registered.requires_approval
            except Exception:
                requires_approval = False

            if requires_approval:
                decision: Any = interrupt(
                    {
                        "tool_call_id": tc.id,
                        "tool_name": tc.name,
                        "arguments": args,
                        "reason": f"Tool '{tc.name}' requires human approval before execution.",
                    }
                )
                approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
                note = decision.get("note") if isinstance(decision, dict) else None

                if not approved:
                    denied_msg = f"Tool execution rejected by user." + (f" Note: {note}" if note else "")
                    tool_turn = ChatTurn(
                        role="tool",
                        tool_call_id=tc.id,
                        content=json.dumps({"ok": False, "error": denied_msg}),
                    )
                    updated_messages.append(tool_turn.model_dump(mode="json"))
                    continue

            tool_res = await tool_service.execute(
                user_id=user_id,
                name=tc.name,
                arguments=args,
                run_id=run_id,
            )
            tool_turn = ChatTurn(
                role="tool",
                tool_call_id=tc.id,
                content=json.dumps(tool_res.model_dump(mode="json"), default=str),
            )
            updated_messages.append(tool_turn.model_dump(mode="json"))

        return {
            "messages": updated_messages,
            "pending_tool_calls": [],
            "interrupt_payload": None,
        }

    def route_after_model(state: AgentState) -> str:
        if state["done"] or not state["pending_tool_calls"]:
            return END
        if state["step_count"] >= state["max_steps"]:
            return END
        return "execute_tools"

    builder = StateGraph(AgentState)
    builder.add_node("call_model", call_model)
    builder.add_node("execute_tools", execute_tools)
    builder.add_edge(START, "call_model")
    builder.add_conditional_edges("call_model", route_after_model, {"execute_tools": "execute_tools", END: END})
    builder.add_edge("execute_tools", "call_model")

    return builder.compile(checkpointer=checkpointer)


def make_resume_command(*, approved: bool, note: str | None = None) -> Command:
    return Command(resume={"approved": approved, "note": note})