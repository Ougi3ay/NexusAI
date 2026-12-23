import asyncio
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.agent.checkpointer import get_postgres_checkpointer
from nexus.modules.agent.graph import AgentState, build_agent_graph
from nexus.modules.agent.schemas import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunStatus,
)
from nexus.modules.models.schemas import CompletionRequest, CompletionResult
from nexus.modules.models.service import ModelRouter

logger = logging.getLogger(__name__)


def _scoped_thread_id(user_id: UUID, thread_id: str) -> str:
    return f"{user_id}:{thread_id}"


def _extract_last_ai_text(messages: list[BaseMessage]) -> str | None:
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            return msg.content if isinstance(msg.content, str) else str(msg.content)
    return None


def _extract_interrupt_payload(state_values: dict[str, Any]) -> dict[str, object] | None:
    action = state_values.get("sensitive_action")
    if action is not None:
        return {
            "reason": "Sensitive operation requires human approval",
            "action": str(action),
        }
    return None


class _StaticCheckpointerContext(AbstractAsyncContextManager[BaseCheckpointSaver[Any]]):
    def __init__(self, checkpointer: BaseCheckpointSaver[Any]) -> None:
        self._checkpointer = checkpointer

    async def __aenter__(self) -> BaseCheckpointSaver[Any]:
        return self._checkpointer

    async def __aexit__(self, *args: object) -> None:
        return None


class AgentOrchestrator:
    """Coordinates stateful LangGraph agent runs, interrupts, and resumes."""

    def __init__(
        self,
        session: AsyncSession,
        checkpointer: BaseCheckpointSaver[str] | None = None,
        *,
        router_timeout_seconds: float = 45.0,
        graph_timeout_seconds: float = 120.0,
    ) -> None:
        self._session = session
        self._router = ModelRouter(session)
        self._checkpointer = checkpointer
        self._router_timeout_seconds = router_timeout_seconds
        self._graph_timeout_seconds = graph_timeout_seconds

    def _checkpointer_ctx(self) -> AbstractAsyncContextManager[BaseCheckpointSaver[Any]]:
        if self._checkpointer is not None:
            return _StaticCheckpointerContext(self._checkpointer)
        return get_postgres_checkpointer(run_setup=False)

    async def _execute_graph(
        self,
        *,
        user_id: UUID,
        thread_id: str,
        input_payload: AgentState | Command[Any],
        model_id: UUID | None,
        runner: Callable[[Any, RunnableConfig], Awaitable[Any]],
    ) -> AgentRunStatus:
        t0 = time.monotonic()
        logger.info("agent.checkpointer_enter thread=%s", thread_id)

        async with self._checkpointer_ctx() as checkpointer:
            logger.info(
                "agent.checkpointer_ready thread=%s elapsed=%.2fs",
                thread_id,
                time.monotonic() - t0,
            )

            async def _complete_fn(req: CompletionRequest) -> CompletionResult:
                scoped_req = req.model_copy(update={"model_id": model_id})
                t_llm = time.monotonic()
                logger.info(
                    "agent.router_start thread=%s model_id=%s",
                    thread_id,
                    model_id,
                )
                try:
                    return await asyncio.wait_for(
                        self._router.complete(user_id=user_id, request=scoped_req),
                        timeout=self._router_timeout_seconds,
                    )
                finally:
                    logger.info(
                        "agent.router_done thread=%s elapsed=%.2fs",
                        thread_id,
                        time.monotonic() - t_llm,
                    )

            graph = build_agent_graph(complete_fn=_complete_fn, checkpointer=checkpointer)
            config: RunnableConfig = {
                "configurable": {"thread_id": _scoped_thread_id(user_id, thread_id)}
            }

            t_graph = time.monotonic()
            logger.info("agent.graph_start thread=%s", thread_id)
            try:
                await asyncio.wait_for(
                    runner(graph, config),
                    timeout=self._graph_timeout_seconds,
                )
            finally:
                logger.info(
                    "agent.graph_done thread=%s elapsed=%.2fs",
                    thread_id,
                    time.monotonic() - t_graph,
                )

            snapshot = await graph.aget_state(config)
            values: dict[str, Any] = dict(snapshot.values) if snapshot.values else {}

            steps = int(values.get("step_count", 0) or 0)
            tokens = int(values.get("tokens_used", 0) or 0)
            messages: list[BaseMessage] = list(values.get("messages") or [])
            response_text = values.get("final_response")
            if not isinstance(response_text, str) or not response_text:
                response_text = _extract_last_ai_text(messages)

            if snapshot.next:
                interrupt_payload = _extract_interrupt_payload(values)
                if interrupt_payload is None and snapshot.interrupts:
                    raw_val = snapshot.interrupts[0].value
                    interrupt_payload = (
                        dict(raw_val) if isinstance(raw_val, dict) else {"detail": str(raw_val)}
                    )
                return AgentRunStatus(
                    thread_id=thread_id,
                    status="interrupted",
                    response=response_text,
                    interrupt_payload=interrupt_payload,
                    steps_executed=steps,
                    tokens_used=tokens,
                )

            error_text = values.get("error")
            if isinstance(error_text, str) and error_text and not response_text:
                return AgentRunStatus(
                    thread_id=thread_id,
                    status="failed",
                    response=None,
                    steps_executed=steps,
                    tokens_used=tokens,
                    error=error_text,
                )

            return AgentRunStatus(
                thread_id=thread_id,
                status="completed",
                response=response_text,
                steps_executed=steps,
                tokens_used=tokens,
                error=error_text if isinstance(error_text, str) else None,
            )

    async def run(self, *, user_id: UUID, request: AgentRunRequest) -> AgentRunStatus:
        """Start or continue a stateful agent execution on a user-scoped thread."""
        initial_state: AgentState = {
            "messages": [HumanMessage(content=request.prompt)],
            "system_prompt": request.system_prompt,
            "step_count": 0,
            "max_steps": request.max_steps,
            "max_tokens": request.max_tokens,
            "tokens_used": 0,
            "approval_keywords": request.require_approval_for_keywords,
            "sensitive_action": None,
            "approved": None,
            "error": None,
            "final_response": None,
        }

        async def _invoke(graph: Any, config: RunnableConfig) -> Any:
            return await graph.ainvoke(initial_state, config=config)

        return await self._execute_graph(
            user_id=user_id,
            thread_id=request.thread_id,
            input_payload=initial_state,
            model_id=request.model_id,
            runner=_invoke,
        )

    async def resume(self, *, user_id: UUID, request: AgentResumeRequest) -> AgentRunStatus:
        """Resume a paused agent run with human approval decision."""
        resume_cmd: Command[Any] = Command(resume=request.decision)

        async def _invoke(graph: Any, config: RunnableConfig) -> Any:
            return await graph.ainvoke(resume_cmd, config=config)

        return await self._execute_graph(
            user_id=user_id,
            thread_id=request.thread_id,
            input_payload=resume_cmd,
            model_id=None,
            runner=_invoke,
        )

    async def stream_run(
        self, *, user_id: UUID, request: AgentRunRequest
    ) -> AsyncIterator[AgentRunStatus]:
        """Yield final AgentRunStatus for SSE streaming endpoints."""
        yield await self.run(user_id=user_id, request=request)