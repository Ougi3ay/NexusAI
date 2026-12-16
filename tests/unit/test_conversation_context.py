from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from nexus.infrastructure.db.models import Message
from nexus.services.conversation import build_context_window


def _make_message(role: str, content: str, index: int = 0) -> Message:
    return Message(
        id=uuid4(),
        conversation_id=uuid4(),
        role=role,
        content=content,
        model_id=None,
        prompt_tokens=10,
        completion_tokens=10,
        cost_usd=Decimal("0"),
        created_at=datetime(2026, 12, 16, 10, 0, index, tzinfo=UTC),
    )


def test_build_context_window_preserves_system_prompt_and_recent_turns() -> None:
    system_prompt = "You are Nexus AI." * 10  # ~170 chars -> ~42 tokens
    history = [
        _make_message("user", "Old message 1 " * 20, index=1),
        _make_message("assistant", "Old reply 1 " * 20, index=2),
        _make_message("user", "Recent question", index=3),
        _make_message("assistant", "Recent answer", index=4),
    ]

    turns = build_context_window(
        system_prompt=system_prompt,
        history=history,
        max_context_tokens=60,
    )

    assert turns[0].role == "system"
    assert turns[0].content == system_prompt
    contents = [t.content for t in turns[1:]]
    assert "Recent question" in contents
    assert "Recent answer" in contents
    assert all("Old message 1" not in c for c in contents)


def test_build_context_window_without_system_prompt() -> None:
    history = [
        _make_message("user", "First turn", index=1),
        _make_message("assistant", "Second turn", index=2),
    ]

    turns = build_context_window(
        system_prompt=None,
        history=history,
        max_context_tokens=1000,
    )

    assert [(t.role, t.content) for t in turns] == [
        ("user", "First turn"),
        ("assistant", "Second turn"),
    ]
