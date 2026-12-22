from decimal import Decimal
from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from nexus.modules.agent.graph import AgentState, build_agent_graph
from nexus.modules.models.schemas import (
    CompletionRequest,
    CompletionResult,
    ProviderType,
    UsageSummary,
)


def _fake_result(content: str, tokens: int = 120) -> CompletionResult:
    return CompletionResult(
        content=content,
        provider=ProviderType.OPENAI,
        model_identifier="gpt-4o-mini",
        model_id=uuid4(),
        used_fallback=False,
        usage=UsageSummary(
            prompt_tokens=tokens // 2,
            completion_tokens=tokens // 2,
            total_tokens=tokens,
            cost_usd=Decimal("0.000100"),
        ),
    )


@pytest.mark.asyncio
async def test_graph_completes_normal_prompt_with_checkpointer() -> None:
    saver = MemorySaver()

    async def _complete(_req: CompletionRequest) -> CompletionResult:
        return _fake_result("LangGraph runtime is operational.", tokens=150)

    graph = build_agent_graph(complete_fn=_complete, checkpointer=saver)
    config: RunnableConfig = {"configurable": {"thread_id": "unit-thread-1"}}

    initial_state: AgentState = {
        "messages": [HumanMessage(content="Summarize architecture")],
        "system_prompt": "Be concise.",
        "step_count": 0,
        "max_steps": 5,
        "max_tokens": 2000,
        "tokens_used": 0,
        "approval_keywords": ["delete all"],
        "sensitive_action": None,
        "approved": None,
        "error": None,
        "final_response": None,
    }

    result = await graph.ainvoke(initial_state, config=config)
    assert result["final_response"] == "LangGraph runtime is operational."
    assert result["step_count"] == 1
    assert result["tokens_used"] == 150


@pytest.mark.asyncio
async def test_graph_interrupt_and_resume_approval() -> None:
    saver = MemorySaver()
    calls = 0

    async def _complete(_req: CompletionRequest) -> CompletionResult:
        nonlocal calls
        calls += 1
        return _fake_result("Executed approved maintenance task.", tokens=200)

    graph = build_agent_graph(complete_fn=_complete, checkpointer=saver)
    config: RunnableConfig = {"configurable": {"thread_id": "unit-thread-hitl"}}

    state: AgentState = {
        "messages": [HumanMessage(content="Please delete all expired temp rows")],
        "system_prompt": None,
        "step_count": 0,
        "max_steps": 5,
        "max_tokens": 2000,
        "tokens_used": 0,
        "approval_keywords": ["delete all"],
        "sensitive_action": None,
        "approved": None,
        "error": None,
        "final_response": None,
    }

    paused = await graph.ainvoke(state, config=config)
    snapshot = await graph.aget_state(config)
    assert snapshot.next
    assert paused.get("final_response") is None
    assert calls == 0

    resumed = await graph.ainvoke(Command(resume={"approved": True}), config=config)
    assert resumed["final_response"] == "Executed approved maintenance task."
    assert calls == 1


@pytest.mark.asyncio
async def test_graph_recovers_when_model_raises() -> None:
    saver = MemorySaver()

    async def _failing_complete(_req: CompletionRequest) -> CompletionResult:
        raise RuntimeError("Provider 500 error")

    graph = build_agent_graph(complete_fn=_failing_complete, checkpointer=saver)
    config: RunnableConfig = {"configurable": {"thread_id": "unit-thread-err"}}

    state: AgentState = {
        "messages": [HumanMessage(content="Run analysis")],
        "system_prompt": None,
        "step_count": 0,
        "max_steps": 3,
        "max_tokens": 2000,
        "tokens_used": 0,
        "approval_keywords": [],
        "sensitive_action": None,
        "approved": None,
        "error": None,
        "final_response": None,
    }

    result = await graph.ainvoke(state, config=config)
    assert result["error"] is not None
    assert "Recovered from error" in (result.get("final_response") or "")
