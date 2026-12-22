import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.models import User
from nexus.modules.chat.models import Conversation, Message


@pytest.mark.asyncio
async def test_e2e_authenticated_session_and_conversation_persistence(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    credentials = {"email": "e2e-agent@nexus.ai", "password": "AgentPassword123!"}

    reg_res = await api_client.post("/api/v1/auth/register", json=credentials)
    assert reg_res.status_code == 201

    login_res = await api_client.post("/api/v1/auth/login", json=credentials)
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = await api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200

    user = (
        await db_session.execute(select(User).where(User.email == credentials["email"]))
    ).scalar_one()

    # Simulate an end-to-end assistant interaction persisted for the authenticated user
    conversation = Conversation(
        user_id=user.id,
        title="Autonomous Task Smoke Test",
        system_prompt="Execute task safely and record outputs.",
    )
    db_session.add(conversation)
    await db_session.flush()

    db_session.add_all(
        [
            Message(
                conversation_id=conversation.id,
                role="user",
                content="Check system readiness.",
                prompt_tokens=5,
            ),
            Message(
                conversation_id=conversation.id,
                role="assistant",
                content="Phase 1 foundation verified; ready for Phase 2 LLM Engine.",
                completion_tokens=11,
            ),
        ]
    )
    await db_session.commit()

    stored_messages = (
        (
            await db_session.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.created_at)
            )
        )
        .scalars()
        .all()
    )

    assert [m.role for m in stored_messages] == ["user", "assistant"]
    assert stored_messages[-1].completion_tokens == 11
