from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from nexus.modules.chat.models import Conversation, Message


class ChatRepository:
    """Data-access layer for conversations and ordered messages."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_conversation(
        self,
        *,
        user_id: uuid.UUID,
        title: str,
        thread_id: str,
        model_id: uuid.UUID | None = None,
    ) -> Conversation:
        conv = Conversation(
            user_id=user_id,
            title=title,
            thread_id=thread_id,
            model_id=model_id,
            status="idle",
        )
        self.session.add(conv)
        await self.session.flush()
        return conv

    async def get_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        *,
        with_messages: bool = False,
    ) -> Conversation | None:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        if with_messages:
            stmt = stmt.options(selectinload(Conversation.messages))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_conversations(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 50,
    ) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(desc(Conversation.updated_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def delete_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> bool:
        conv = await self.get_conversation(user_id, conversation_id)
        if conv is None:
            return False
        await self.session.delete(conv)
        await self.session.flush()
        return True

    async def set_status(self, conv: Conversation, status: str) -> None:
        conv.status = status
        await self.session.flush()

    async def next_seq(self, conversation_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(Message.seq), 0)).where(
            Message.conversation_id == conversation_id
        )
        current_max = (await self.session.execute(stmt)).scalar_one()
        return int(current_max) + 1

    async def append_message(
        self,
        *,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        tool_calls_json: list[dict[str, Any]] | None = None,
        tool_call_id: str | None = None,
        citations_json: list[dict[str, Any]] | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> Message:
        seq = await self.next_seq(conversation_id)
        msg = Message(
            conversation_id=conversation_id,
            seq=seq,
            role=role,
            content=content,
            tool_calls_json=list(tool_calls_json or []),
            tool_call_id=tool_call_id,
            citations_json=list(citations_json or []),
            metadata_json=dict(metadata_json or {}),
        )
        self.session.add(msg)
        await self.session.flush()
        return msg