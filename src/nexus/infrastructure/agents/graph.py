from collections.abc import Awaitable, Callable
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt

from nexus.core.domain.llm import ChatTurn, CompletionRequest, CompletionResult


class AgentState(TypedDict):
    """Typed state persisted across LangGraph checkpoints."""

    messages: Annotated[list[BaseMessage], add_messages]
    system_prompt: str | None
    step_count: int
    max_steps: int
    max_tokens: int
    tokens_used: int
    approval_keywords: list[str]
    sensitive_action: str | None
    approved: bool | None
    error: str | None
    final_response: str | None


CompleteFn = Callable[[CompletionRequest], Awaitable[CompletionResult]]


def _build_turns(state: AgentState) -> list[ChatTurn]:
    """Convert graph state messages and optional system prompt into provider-agnostic turns."""
    turns: list[ChatTurn] = []
    if state.get("system_prompt"):
        turns.append(ChatTurn(role="system", content=str(state["system_prompt"])))

    for msg in state["messages"]:
        if isinstance(msg, HumanMessage):
            role = "user"
        elif isinstance(msg, AIMessage):
            role = "assistant"
        elif isinstance(msg, SystemMessage):
            role = "system"
        else:
            role = "user"

        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        turns.append(ChatTurn(role=role, content=content))

    return turns


def build_agent_graph(
    *,
    complete_fn: CompleteFn,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> CompiledStateGraph[AgentState, None, AgentState, AgentState]:
    """Build and compile the Phase 4 stateful single-agent StateGraph."""

    async def reason_node(state: AgentState) -> dict[str, object]:
        next_step = state["step_count"] + 1
        if next_step > state["max_steps"]:
            return {
                "step_count": next_step,
                "error": f"Execution limit exceeded: max_steps ({state['max_steps']}) reached",
            }
        if state["tokens_used"] >= state["max_tokens"]:
            return {
                "step_count": next_step,
                "error": f"Execution limit exceeded: max_tokens ({state['max_tokens']}) reached",
            }

        latest_user_text = ""
        for msg in reversed(state["messages"]):
            if isinstance(msg, HumanMessage):
                latest_user_text = (
                    msg.content if isinstance(msg.content, str) else str(msg.content)
                )
                break

        matched_keyword = next(
            (kw for kw in state["approval_keywords"] if kw.lower() in latest_user_text.lower()),
            None,
        )
        if matched_keyword and state.get("approved") is None:
            return {
                "step_count": next_step,
                "sensitive_action": latest_user_text,
            }

        try:
            result = await complete_fn(
                CompletionRequest(
                    messages=_build_turns(state),
                    max_tokens=min(2048, max(64, state["max_tokens"] - state["tokens_used"])),
                )
            )
        except Exception as exc:
            return {
                "step_count": next_step,
                "error": f"Model execution error: {exc}",
            }

        new_tokens = state["tokens_used"] + result.usage.total_tokens
        return {
            "step_count": next_step,
            "tokens_used": new_tokens,
            "messages": [AIMessage(content=result.content)],
            "final_response": result.content,
            "error": None,
        }

    def human_approval_node(state: AgentState) -> dict[str, object]:
        decision = interrupt(
            {
                "reason": "Sensitive operation requires human approval",
                "action": state.get("sensitive_action"),
            }
        )
        approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
        return {
            "approved": approved,
            "sensitive_action": None if approved else state.get("sensitive_action"),
        }

    async def recover_node(state: AgentState) -> dict[str, object]:
        if state.get("approved") is False:
            msg = "Action was not approved by human reviewer; task halted safely."
            return {
                "final_response": msg,
                "messages": [AIMessage(content=msg)],
            }

        err = state.get("error") or "Unexpected agent error"
        fallback_msg = f"Recovered from error: {err}. Please refine your request or try again."
        return {
            "final_response": fallback_msg,
            "messages": [AIMessage(content=fallback_msg)],
        }

    def route_after_reason(state: AgentState) -> str:
        if state.get("error"):
            return "recover"
        if state.get("sensitive_action") and state.get("approved") is None:
            return "approval"
        return "end"

    def route_after_approval(state: AgentState) -> str:
        if state.get("approved"):
            return "reason"
        return "recover"

    builder = StateGraph(AgentState)
    builder.add_node("reason", reason_node)
    builder.add_node("approval", human_approval_node)
    builder.add_node("recover", recover_node)

    builder.add_edge(START, "reason")
    builder.add_conditional_edges(
        "reason",
        route_after_reason,
        {
            "approval": "approval",
            "recover": "recover",
            "end": END,
        },
    )
    builder.add_conditional_edges(
        "approval",
        route_after_approval,
        {
            "reason": "reason",
            "recover": "recover",
        },
    )
    builder.add_edge("recover", END)

    return builder.compile(checkpointer=checkpointer)