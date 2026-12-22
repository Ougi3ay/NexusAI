from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.models import RefreshToken, User
from nexus.modules.chat.models import Conversation, Message
from nexus.modules.observability.models import Memory
from nexus.shared.security import generate_refresh_token, hash_password


@pytest.mark.asyncio
async def test_user_conversation_message_and_memory_persistence(db_session: AsyncSession) -> None:
    user = User(
        email="architect@nexus.ai",
        hashed_password=hash_password("SecurePass123!"),
        role="user",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    conversation = Conversation(
        user_id=user.id,
        title="Architecture Review",
        system_prompt="You are Nexus AI.",
        extra_metadata={"phase": 1},
    )
    db_session.add(conversation)
    await db_session.flush()

    message = Message(
        conversation_id=conversation.id,
        role="user",
        content="Design Phase 1 tests.",
        prompt_tokens=12,
        completion_tokens=0,
    )
    memory = Memory(
        user_id=user.id,
        memory_type="semantic",
        content="Prefers modular monolith with async SQLAlchemy.",
        embedding=[0.01] * 1536,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add_all([message, memory])
    await db_session.commit()

    fetched_messages = (
        (
            await db_session.execute(
                select(Message).where(Message.conversation_id == conversation.id)
            )
        )
        .scalars()
        .all()
    )
    fetched_memories = (
        (await db_session.execute(select(Memory).where(Memory.user_id == user.id))).scalars().all()
    )

    assert len(fetched_messages) == 1
    assert fetched_messages[0].content == "Design Phase 1 tests."
    assert len(fetched_memories) == 1
    assert fetched_memories[0].memory_type == "semantic"


@pytest.mark.asyncio
async def test_duplicate_user_email_and_refresh_token_rotation_link(
    db_session: AsyncSession,
) -> None:
    user = User(
        email="dup@nexus.ai",
        hashed_password=hash_password("SecurePass123!"),
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    _, hash_1, exp_1 = generate_refresh_token()
    _, hash_2, exp_2 = generate_refresh_token()
    tok_1 = RefreshToken(user_id=user.id, token_hash=hash_1, expires_at=exp_1)
    tok_2 = RefreshToken(user_id=user.id, token_hash=hash_2, expires_at=exp_2)
    db_session.add_all([tok_1, tok_2])
    await db_session.flush()

    tok_1.revoked_at = datetime.now(UTC)
    tok_1.replaced_by_id = tok_2.id
    await db_session.commit()

    assert tok_1.replaced_by_id == tok_2.id

    duplicate = User(
        email="dup@nexus.ai",
        hashed_password=hash_password("AnotherPass123!"),
        role="user",
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()
