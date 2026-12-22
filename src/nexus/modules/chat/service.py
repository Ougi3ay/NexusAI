import json
from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from nexus.modules.chat.models import Conversation, Message
from nexus.modules.chat.schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationUpdate,
    MessageItem,
    SendMessageRequest,
    SendMessageResponse,
)
from nexus.modules.models.schemas import ChatTurn, CompletionRequest
from nexus.modules.models.service import ModelRouter

DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_TOKENS = 2048


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist or does not belong to the user."""


def _estimate_tokens(text: str) -> int:
    """Fast character-based token estimate (~4 chars per token, minimum 1)."""
    return max(1, len(text) // 4)


def build_context_window(
    *,
    system_prompt: str | None,
    history: list[Message],
    max_context_tokens: int,
) -> list[ChatTurn]:
    """Assemble LLM turns preserving system prompt and most recent messages within budget."""
    turns: list[ChatTurn] = []
    remaining_budget = max_context_tokens

    if system_prompt and system_prompt.strip():
        sys_tokens = _estimate_tokens(system_prompt)
        turns.append(ChatTurn(role="system", content=system_prompt))
        remaining_budget = max(0, remaining_budget - sys_tokens)

    selected: list[ChatTurn] = []
    for msg in reversed(history):
        msg_tokens = _estimate_tokens(msg.content)
        if selected and msg_tokens > remaining_budget:
            break
        selected.append(ChatTurn(role=msg.role, content=msg.content))
        remaining_budget = max(0, remaining_budget - msg_tokens)

    selected.reverse()
    turns.extend(selected)
    return turns


def _to_message_item(msg: Message) -> MessageItem:
    return MessageItem(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        model_id=msg.model_id,
        prompt_tokens=msg.prompt_tokens,
        completion_tokens=msg.completion_tokens,
        cost_usd=msg.cost_usd,
        created_at=msg.created_at,
    )


def _to_summary(conv: Conversation) -> ConversationSummary:
    return ConversationSummary(
        id=conv.id,
        title=conv.title,
        default_model_id=conv.default_model_id,
        system_prompt=conv.system_prompt,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


class ConversationService:
    """Manages conversation threads, context truncation, and persisted LLM interactions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._router = ModelRouter(session)

    async def create_conversation(
        self, *, user_id: UUID, payload: ConversationCreate
    ) -> ConversationSummary:
        conv = Conversation(
            user_id=user_id,
            title=payload.title,
            default_model_id=payload.default_model_id,
            system_prompt=payload.system_prompt,
            extra_metadata=payload.metadata,
        )
        self._session.add(conv)
        await self._session.flush()
        await self._session.refresh(conv)
        return _to_summary(conv)

    async def list_conversations(
        self, *, user_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[ConversationSummary]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_summary(row) for row in rows]

    async def _get_owned_conversation(
        self, *, user_id: UUID, conversation_id: UUID, with_messages: bool = False
    ) -> Conversation:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        if with_messages:
            stmt = stmt.options(selectinload(Conversation.messages))

        conv = (await self._session.execute(stmt)).scalar_one_or_none()
        if conv is None:
            raise ConversationNotFoundError("Conversation not found")
        return conv

    async def _prepare_turn(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        payload: SendMessageRequest,
    ) -> tuple[Conversation, Message, list[ChatTurn], UUID | None]:
        conv = await self._get_owned_conversation(
            user_id=user_id,
            conversation_id=conversation_id,
            with_messages=True,
        )

        user_msg = Message(
            conversation_id=conv.id,
            role="user",
            content=payload.content,
            prompt_tokens=_estimate_tokens(payload.content),
        )
        self._session.add(user_msg)
        await self._session.flush()
        await self._session.refresh(user_msg)

        if not conv.title:
            conv.title = payload.content.strip()[:80]

        history = [*conv.messages, user_msg]
        context_turns = build_context_window(
            system_prompt=conv.system_prompt,
            history=history,
            max_context_tokens=payload.max_context_tokens,
        )
        target_model_id = payload.model_id or conv.default_model_id
        return conv, user_msg, context_turns, target_model_id

    async def get_conversation(self, *, user_id: UUID, conversation_id: UUID) -> ConversationDetail:
        conv = await self._get_owned_conversation(
            user_id=user_id,
            conversation_id=conversation_id,
            with_messages=True,
        )
        return ConversationDetail(
            id=conv.id,
            title=conv.title,
            default_model_id=conv.default_model_id,
            system_prompt=conv.system_prompt,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            messages=[_to_message_item(m) for m in conv.messages],
        )

    async def update_conversation(
        self, *, user_id: UUID, conversation_id: UUID, payload: ConversationUpdate
    ) -> ConversationSummary:
        conv = await self._get_owned_conversation(user_id=user_id, conversation_id=conversation_id)
        if payload.title is not None:
            conv.title = payload.title
        if payload.default_model_id is not None:
            conv.default_model_id = payload.default_model_id
        if payload.system_prompt is not None:
            conv.system_prompt = payload.system_prompt

        await self._session.flush()
        await self._session.refresh(conv)
        return _to_summary(conv)

    async def delete_conversation(self, *, user_id: UUID, conversation_id: UUID) -> None:
        conv = await self._get_owned_conversation(user_id=user_id, conversation_id=conversation_id)
        await self._session.delete(conv)
        await self._session.flush()

    async def send_message(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        payload: SendMessageRequest,
    ) -> SendMessageResponse:
        conv, user_msg, context_turns, target_model_id = await self._prepare_turn(
            user_id=user_id,
            conversation_id=conversation_id,
            payload=payload,
        )

        completion = await self._router.complete(
            user_id=user_id,
            request=CompletionRequest(
                model_id=target_model_id,
                messages=context_turns,
                temperature=(
                    DEFAULT_TEMPERATURE if payload.temperature is None else payload.temperature
                ),
                max_tokens=(
                    DEFAULT_MAX_TOKENS if payload.max_tokens is None else payload.max_tokens
                ),
            ),
        )

        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=completion.content,
            model_id=completion.model_id,
            prompt_tokens=completion.usage.prompt_tokens,
            completion_tokens=completion.usage.completion_tokens,
            cost_usd=completion.usage.cost_usd,
        )
        self._session.add(assistant_msg)
        await self._session.flush()
        await self._session.refresh(assistant_msg)

        return SendMessageResponse(
            conversation_id=conv.id,
            user_message=_to_message_item(user_msg),
            assistant_message=_to_message_item(assistant_msg),
            used_fallback=completion.used_fallback,
        )

    async def stream_message(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        payload: SendMessageRequest,
    ) -> AsyncIterator[str]:
        """Persist user turn, stream SSE delta events, and persist final assistant message."""
        conv, user_msg, context_turns, target_model_id = await self._prepare_turn(
            user_id=user_id,
            conversation_id=conversation_id,
            payload=payload,
        )

        chunks: list[str] = []
        async for token in self._router.stream_complete(
            user_id=user_id,
            request=CompletionRequest(
                model_id=target_model_id,
                messages=context_turns,
                temperature=(
                    DEFAULT_TEMPERATURE if payload.temperature is None else payload.temperature
                ),
                max_tokens=(
                    DEFAULT_MAX_TOKENS if payload.max_tokens is None else payload.max_tokens
                ),
            ),
        ):
            chunks.append(token)
            yield f"data: {json.dumps({'type': 'delta', 'content': token})}\n\n"

        full_content = "".join(chunks)
        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=full_content,
            model_id=target_model_id,
            prompt_tokens=sum(_estimate_tokens(t.content) for t in context_turns),
            completion_tokens=_estimate_tokens(full_content),
        )
        self._session.add(assistant_msg)
        await self._session.flush()
        await self._session.refresh(assistant_msg)

        done_payload = {
            "type": "done",
            "conversation_id": str(conv.id),
            "user_message_id": str(user_msg.id),
            "assistant_message_id": str(assistant_msg.id),
        }
        yield f"data: {json.dumps(done_payload)}\n\n"
