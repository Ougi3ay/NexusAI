from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from nexus.modules.agent.graph import build_agent_graph, make_resume_command
from nexus.modules.agent.models import AgentRun
from nexus.modules.agent.repository import AgentRepository
from nexus.modules.agent.schemas import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunResponse,
    InterruptPayload,
)
from nexus.modules.models.service import ModelExecutionService
from nexus.modules.observability.service import ObservabilityService, log_event
from nexus.modules.rag.context import (
    current_rag_run_id,
    current_rag_service,
    current_rag_user_id,
)
from nexus.modules.rag.service import RagService
from nexus.modules.tools.registry import ToolRegistry
from nexus.modules.tools.service import ToolExecutionService


class AgentRunNotFoundError(LookupError):
    """Raised when an AgentRun thread does not exist for the user."""


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000.0, 1)


@asynccontextmanager
async def bind_rag_context(
    rag_service: RagService,
    *,
    user_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
):
    svc_tok = current_rag_service.set(rag_service)
    user_tok = current_rag_user_id.set(user_id)
    run_tok = current_rag_run_id.set(run_id)
    try:
        yield
    finally:
        current_rag_run_id.reset(run_tok)
        current_rag_user_id.reset(user_tok)
        current_rag_service.reset(svc_tok)


class AgentService:
    """Application service orchestrating LangGraph agent runs, RAG context, and HITL resume."""

    def __init__(
        self,
        *,
        repo: AgentRepository,
        model_service: ModelExecutionService,
        tool_service: ToolExecutionService,
        tool_registry: ToolRegistry,
        rag_service: RagService,
        observability: ObservabilityService,
        checkpointer: Any,
    ) -> None:
        self.repo = repo
        self.model_service = model_service
        self.tool_service = tool_service
        self.tool_registry = tool_registry
        self.rag_service = rag_service
        self.observability = observability
        self.graph = build_agent_graph(
            model_service=model_service,
            tool_service=tool_service,
            tool_registry=tool_registry,
            checkpointer=checkpointer,
        )

    def _to_response(self, run: AgentRun) -> AgentRunResponse:
        interrupt_model: InterruptPayload | None = None
        if run.interrupt_payload:
            interrupt_model = InterruptPayload.model_validate(run.interrupt_payload)

        return AgentRunResponse(
            run_id=run.id,
            thread_id=run.thread_id,
            status=run.status,  # type: ignore[arg-type]
            output=run.final_output or "",
            interrupt=interrupt_model,
            error=run.error_message,
            created_at=run.created_at,
            ended_at=run.ended_at,
        )

    async def _collect_interrupt(self, config: dict[str, Any]) -> dict[str, Any] | None:
        snapshot = await self.graph.aget_state(config)
        tasks = getattr(snapshot, "tasks", ()) or ()
        for task in tasks:
            interrupts = getattr(task, "interrupts", ()) or ()
            if interrupts:
                val = getattr(interrupts[0], "value", None)
                if isinstance(val, dict):
                    return val
                return {
                    "tool_call_id": "",
                    "tool_name": "unknown",
                    "arguments": {},
                    "reason": str(val),
                }
        return None

    async def run(self, *, user_id: uuid.UUID, req: AgentRunRequest) -> AgentRunResponse:
        thread_id = req.thread_id or str(uuid.uuid4())
        trace_run = await self.observability.start_run(
            user_id=user_id,
            name="agent.run",
            metadata={"thread_id": thread_id},
        )
        run = await self.repo.create_run(
            user_id=user_id,
            thread_id=thread_id,
            trace_run_id=trace_run.id,
        )
        started = time.perf_counter()
        config = {"configurable": {"thread_id": thread_id}}

        initial_state = {
            "user_id": str(user_id),
            "run_id": str(trace_run.id),
            "messages": [m.model_dump(mode="json") for m in req.messages],
            "model_id": str(req.model_id) if req.model_id else None,
            "model_identifier": req.model_identifier,
            "tool_names": req.tool_names,
            "auto_bind_tools": req.auto_bind_tools,
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
            "max_steps": req.max_steps,
            "step_count": 0,
            "pending_tool_calls": [],
            "last_output": "",
            "interrupt_payload": None,
            "done": False,
        }

        try:
            graph_started = time.perf_counter()
            async with bind_rag_context(self.rag_service, user_id=user_id, run_id=trace_run.id):
                final_state = await self.graph.ainvoke(initial_state, config=config)
            graph_invoke_ms = _elapsed_ms(graph_started)

            interrupt_started = time.perf_counter()
            interrupt_data = await self._collect_interrupt(config)
            interrupt_collect_ms = _elapsed_ms(interrupt_started)

            if interrupt_data is not None:
                await self.repo.update_run_state(
                    run,
                    status="interrupted",
                    interrupt_payload=interrupt_data,
                    final_output=final_state.get("last_output", ""),
                )
                log_event(
                    "agent.run.interrupted",
                    run_id=str(run.id),
                    thread_id=thread_id,
                    graph_invoke_ms=graph_invoke_ms,
                    interrupt_collect_ms=interrupt_collect_ms,
                    total_ms=_elapsed_ms(started),
                )
                return self._to_response(run)

            output = str(final_state.get("last_output", ""))
            await self.repo.update_run_state(
                run,
                status="completed",
                final_output=output,
                ended_at=datetime.now(UTC),
            )
            await self.observability.finish_run(
                trace_run.id,
                status="ok",
                started_monotonic=started,
            )
            log_event(
                "agent.run.completed",
                run_id=str(run.id),
                thread_id=thread_id,
                graph_invoke_ms=graph_invoke_ms,
                interrupt_collect_ms=interrupt_collect_ms,
                total_ms=_elapsed_ms(started),
            )
            return self._to_response(run)
        except Exception as exc:
            await self.repo.update_run_state(
                run,
                status="failed",
                error_message=str(exc),
                ended_at=datetime.now(UTC),
            )
            await self.observability.finish_run(
                trace_run.id,
                status="error",
                started_monotonic=started,
                error_message=str(exc),
            )
            log_event(
                "agent.run.failed",
                run_id=str(run.id),
                thread_id=thread_id,
                total_ms=_elapsed_ms(started),
                error=str(exc),
            )
            raise

    async def resume(self, *, user_id: uuid.UUID, req: AgentResumeRequest) -> AgentRunResponse:
        run = await self.repo.get_run_by_thread(user_id, req.thread_id)
        if run is None:
            raise AgentRunNotFoundError(f"Agent run for thread '{req.thread_id}' not found")

        started = time.perf_counter()
        config = {"configurable": {"thread_id": req.thread_id}}
        cmd = make_resume_command(approved=req.approved, note=req.note)

        try:
            graph_started = time.perf_counter()
            async with bind_rag_context(
                self.rag_service,
                user_id=user_id,
                run_id=run.trace_run_id,
            ):
                final_state = await self.graph.ainvoke(cmd, config=config)
            graph_invoke_ms = _elapsed_ms(graph_started)

            interrupt_started = time.perf_counter()
            interrupt_data = await self._collect_interrupt(config)
            interrupt_collect_ms = _elapsed_ms(interrupt_started)

            if interrupt_data is not None:
                await self.repo.update_run_state(
                    run,
                    status="interrupted",
                    interrupt_payload=interrupt_data,
                    final_output=final_state.get("last_output", ""),
                )
                log_event(
                    "agent.resume.interrupted",
                    run_id=str(run.id),
                    thread_id=req.thread_id,
                    graph_invoke_ms=graph_invoke_ms,
                    interrupt_collect_ms=interrupt_collect_ms,
                    total_ms=_elapsed_ms(started),
                )
                return self._to_response(run)

            output = str(final_state.get("last_output", ""))
            await self.repo.update_run_state(
                run,
                status="completed",
                final_output=output,
                ended_at=datetime.now(UTC),
            )
            if run.trace_run_id is not None:
                await self.observability.finish_run(
                    run.trace_run_id,
                    status="ok",
                    started_monotonic=started,
                )
            log_event(
                "agent.resume.completed",
                run_id=str(run.id),
                thread_id=req.thread_id,
                graph_invoke_ms=graph_invoke_ms,
                interrupt_collect_ms=interrupt_collect_ms,
                total_ms=_elapsed_ms(started),
            )
            return self._to_response(run)
        except Exception as exc:
            await self.repo.update_run_state(
                run,
                status="failed",
                error_message=str(exc),
                ended_at=datetime.now(UTC),
            )
            if run.trace_run_id is not None:
                await self.observability.finish_run(
                    run.trace_run_id,
                    status="error",
                    started_monotonic=started,
                    error_message=str(exc),
                )
            log_event(
                "agent.resume.failed",
                run_id=str(run.id),
                thread_id=req.thread_id,
                total_ms=_elapsed_ms(started),
                error=str(exc),
            )
            raise