from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from nexus.modules.agent.schemas import AgentResumeRequest, AgentRunRequest
from nexus.modules.agent.service import AgentRunNotFoundError, AgentService
from nexus.modules.chat.models import Conversation, Message
from nexus.modules.chat.repository import ChatRepository
from nexus.modules.chat.schemas import (
    ConversationDetailResponse,
    ConversationResponse,
    MessageResponse,
    ResumeChatRequest,
    SendMessageRequest,
    SendMessageResponse,
)
from nexus.modules.models.schemas import ChatTurn, CompletionRequest, ToolCall
from nexus.modules.models.service import ModelExecutionService
from nexus.modules.observability.service import log_event

MAX_HISTORY_TURNS = 24


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist for the user."""


def _format_sse(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000.0, 1)


def _build_history_turns(
    messages: list[Message],
    latest_user_msg: Message,
    *,
    limit: int = MAX_HISTORY_TURNS,
) -> list[ChatTurn]:
    combined = [m for m in messages if m.id != latest_user_msg.id] + [latest_user_msg]
    window = combined[-limit:] if limit > 0 else combined
    return [
        ChatTurn(
            role=m.role,  # type: ignore[arg-type]
            content=m.content,
            tool_calls=[ToolCall.model_validate(tc) for tc in (m.tool_calls_json or [])],
            tool_call_id=m.tool_call_id,
        )
        for m in window
        if m.role in ("system", "user", "assistant", "tool") and (m.content or m.tool_calls_json)
    ]


class ChatService:
    """Application service for stateful chat turns, HITL resume, and SSE streaming."""

    def __init__(
        self,
        *,
        repo: ChatRepository,
        agent_service: AgentService,
        model_service: ModelExecutionService,
    ) -> None:
        self.repo = repo
        self.agent_service = agent_service
        self.model_service = model_service

    def _to_conv_response(self, conv: Conversation) -> ConversationResponse:
        return ConversationResponse(
            id=conv.id,
            title=conv.title,
            thread_id=conv.thread_id,
            model_id=conv.model_id,
            status=conv.status,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

    def _to_msg_response(self, msg: Message) -> MessageResponse:
        return MessageResponse(
            id=msg.id,
            seq=msg.seq,
            role=msg.role,  # type: ignore[arg-type]
            content=msg.content,
            tool_calls=[ToolCall.model_validate(tc) for tc in (msg.tool_calls_json or [])],
            tool_call_id=msg.tool_call_id,
            citations=msg.citations_json or [],  # type: ignore[arg-type]
            created_at=msg.created_at,
        )

    async def create_conversation(
        self,
        *,
        user_id: uuid.UUID,
        title: str,
        model_id: uuid.UUID | None = None,
    ) -> ConversationResponse:
        thread_id = f"chat-{uuid.uuid4()}"
        conv = await self.repo.create_conversation(
            user_id=user_id,
            title=title,
            thread_id=thread_id,
            model_id=model_id,
        )
        return self._to_conv_response(conv)

    async def list_conversations(self, user_id: uuid.UUID) -> list[ConversationResponse]:
        rows = await self.repo.list_conversations(user_id)
        return [self._to_conv_response(r) for r in rows]

    async def get_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> ConversationDetailResponse:
        conv = await self.repo.get_conversation(user_id, conversation_id, with_messages=True)
        if conv is None:
            raise ConversationNotFoundError("Conversation not found")
        return ConversationDetailResponse(
            **self._to_conv_response(conv).model_dump(),
            messages=[self._to_msg_response(m) for m in conv.messages],
        )

    async def delete_conversation(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        return await self.repo.delete_conversation(user_id, conversation_id)

    async def send_message(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        req: SendMessageRequest,
    ) -> SendMessageResponse:
        started = time.perf_counter()
        conv = await self.repo.get_conversation(user_id, conversation_id, with_messages=True)
        if conv is None:
            raise ConversationNotFoundError("Conversation not found")

        user_msg = await self.repo.append_message(
            conversation_id=conv.id,
            role="user",
            content=req.content,
        )
        if conv.title == "New Chat":
            conv.title = req.content.strip()[:60] or "New Chat"

        history_turns = _build_history_turns(conv.messages, user_msg)
        effective_model_id = req.model_id or conv.model_id

        if req.use_agent:
            llm_started = time.perf_counter()
            agent_res = await self.agent_service.run(
                user_id=user_id,
                req=AgentRunRequest(
                    thread_id=conv.thread_id,
                    messages=history_turns,
                    model_id=effective_model_id,
                    model_identifier=req.model_identifier,
                    tool_names=req.tool_names,
                    auto_bind_tools=req.auto_bind_tools,
                    temperature=req.temperature,
                    max_tokens=req.max_tokens,
                ),
            )
            llm_ms = _elapsed_ms(llm_started)
            await self.repo.set_status(
                conv,
                "interrupted" if agent_res.status == "interrupted" else "idle",
            )
            assistant_msg = await self.repo.append_message(
                conversation_id=conv.id,
                role="assistant",
                content=agent_res.output,
                tool_calls_json=[tc.model_dump(mode="json") for tc in agent_res.tool_calls],
                citations_json=[c.model_dump(mode="json") for c in agent_res.citations],
            )
            log_event(
                "chat.send.completed",
                conversation_id=str(conv.id),
                mode="agent",
                status=agent_res.status,
                llm_ms=llm_ms,
                total_ms=_elapsed_ms(started),
            )
            return SendMessageResponse(
                conversation=self._to_conv_response(conv),
                user_message=self._to_msg_response(user_msg),
                assistant_message=self._to_msg_response(assistant_msg),
                interrupt=agent_res.interrupt,
            )

        llm_started = time.perf_counter()
        comp_res = await self.model_service.complete(
            user_id,
            CompletionRequest(
                model_id=effective_model_id,
                model_identifier=req.model_identifier,
                messages=history_turns,
                temperature=req.temperature,
                max_tokens=req.max_tokens,
            ),
        )
        llm_ms = _elapsed_ms(llm_started)
        assistant_msg = await self.repo.append_message(
            conversation_id=conv.id,
            role="assistant",
            content=comp_res.content,
            tool_calls_json=[tc.model_dump(mode="json") for tc in comp_res.tool_calls],
        )
        log_event(
            "chat.send.completed",
            conversation_id=str(conv.id),
            mode="completion",
            llm_ms=llm_ms,
            total_ms=_elapsed_ms(started),
        )
        return SendMessageResponse(
            conversation=self._to_conv_response(conv),
            user_message=self._to_msg_response(user_msg),
            assistant_message=self._to_msg_response(assistant_msg),
        )

    async def resume_message(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        req: ResumeChatRequest,
    ) -> SendMessageResponse:
        started = time.perf_counter()
        conv = await self.repo.get_conversation(user_id, conversation_id, with_messages=True)
        if conv is None:
            raise ConversationNotFoundError("Conversation not found")

        try:
            agent_res = await self.agent_service.resume(
                user_id=user_id,
                req=AgentResumeRequest(
                    thread_id=conv.thread_id,
                    approved=req.approved,
                    note=req.note,
                ),
            )
        except AgentRunNotFoundError as exc:
            raise ConversationNotFoundError("No active agent run for conversation") from exc

        await self.repo.set_status(
            conv,
            "interrupted" if agent_res.status == "interrupted" else "idle",
        )
        last_user = next((m for m in reversed(conv.messages) if m.role == "user"), None)
        if last_user is None:
            last_user = await self.repo.append_message(
                conversation_id=conv.id,
                role="user",
                content="[resumed]",
            )
        assistant_msg = await self.repo.append_message(
            conversation_id=conv.id,
            role="assistant",
            content=agent_res.output,
            tool_calls_json=[tc.model_dump(mode="json") for tc in agent_res.tool_calls],
            citations_json=[c.model_dump(mode="json") for c in agent_res.citations],
        )
        log_event(
            "chat.resume.completed",
            conversation_id=str(conv.id),
            status=agent_res.status,
            total_ms=_elapsed_ms(started),
        )
        return SendMessageResponse(
            conversation=self._to_conv_response(conv),
            user_message=self._to_msg_response(last_user),
            assistant_message=self._to_msg_response(assistant_msg),
            interrupt=agent_res.interrupt,
        )

    async def stream_message(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        req: SendMessageRequest,
    ) -> AsyncIterator[str]:
        started = time.perf_counter()
        conv = await self.repo.get_conversation(user_id, conversation_id, with_messages=True)
        if conv is None:
            yield _format_sse("error", {"code": "not_found", "message": "Conversation not found"})
            return

        content = req.content.strip()
        if not content:
            yield _format_sse(
                "error",
                {"code": "invalid_request", "message": "Message content cannot be empty"},
            )
            return

        user_msg = await self.repo.append_message(
            conversation_id=conv.id,
            role="user",
            content=content,
        )
        if conv.title == "New Chat":
            conv.title = content[:60] or "New Chat"
        await self.repo.set_status(conv, "streaming")

        history_turns = _build_history_turns(conv.messages, user_msg)
        if not history_turns:
            history_turns = [ChatTurn(role="user", content=content)]

        effective_model_id = req.model_id or conv.model_id
        chunks: list[str] = []
        first_event_ms: float | None = None
        first_delta_ms: float | None = None
        event_count = 0

        try:
            async for event in self.model_service.stream_complete(
                user_id,
                CompletionRequest(
                    model_id=effective_model_id,
                    model_identifier=req.model_identifier,
                    messages=history_turns,
                    temperature=req.temperature,
                    max_tokens=req.max_tokens,
                ),
            ):
                event_count += 1
                now_ms = _elapsed_ms(started)
                if first_event_ms is None:
                    first_event_ms = now_ms

                if event.kind == "delta":
                    text = str(event.payload.get("text", ""))
                    if text and first_delta_ms is None:
                        first_delta_ms = now_ms
                    chunks.append(text)

                yield _format_sse(
                    event.kind,
                    {
                        "kind": event.kind,
                        "model_identifier": event.model_identifier,
                        "used_fallback": event.used_fallback,
                        **event.payload,
                    },
                )

            final_text = "".join(chunks)
            if final_text.strip():
                await self.repo.append_message(
                    conversation_id=conv.id,
                    role="assistant",
                    content=final_text,
                )
            else:
                log_event(
                    "chat.stream.empty_output",
                    conversation_id=str(conv.id),
                    model_id=str(effective_model_id),
                    event_count=event_count,
                    first_event_ms=first_event_ms,
                    total_ms=_elapsed_ms(started),
                )

            await self.repo.set_status(conv, "idle")
            total_ms = _elapsed_ms(started)
            log_event(
                "chat.stream.completed",
                conversation_id=str(conv.id),
                model_id=str(effective_model_id),
                event_count=event_count,
                first_event_ms=first_event_ms,
                first_delta_ms=first_delta_ms,
                total_ms=total_ms,
            )
            yield _format_sse(
                "done",
                {
                    "conversation_id": str(conv.id),
                    "status": "completed",
                    "timing": {
                        "first_event_ms": first_event_ms,
                        "first_delta_ms": first_delta_ms,
                        "total_ms": total_ms,
                        "event_count": event_count,
                    },
                },
            )
        except Exception as exc:
            await self.repo.set_status(conv, "error")
            log_event(
                "chat.stream.failed",
                conversation_id=str(conv.id),
                event_count=event_count,
                first_event_ms=first_event_ms,
                first_delta_ms=first_delta_ms,
                total_ms=_elapsed_ms(started),
                error=str(exc),
            )
            yield _format_sse("error", {"code": "stream_failed", "message": str(exc)})