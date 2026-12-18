"""Context engineering, token budgeting, summarization, and memory isolation tests."""

import asyncio
from datetime import datetime, timedelta, timezone

from app.models.conversation import Conversation, ConversationSummary, Message
from app.models.user import User
from app.services.context_service import ContextEngineeringService
from tests.conftest import auth_headers, register_user


def test_memory_crud_approval_and_user_isolation(test_env):
    client = test_env["client"]
    alice = register_user(client, email="mem_alice@example.com")
    bob = register_user(client, email="mem_bob@example.com")
    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    # Create unapproved memory and approved memory
    pending = client.post(
        "/api/memories",
        json={
            "memory_content": "Unapproved secret project alpha.",
            "memory_category": "project",
            "approved": False,
        },
        headers=alice_h,
    ).json()

    approved = client.post(
        "/api/memories",
        json={
            "memory_content": "Always respond with FastAPI Python examples.",
            "memory_category": "technical",
            "approved": True,
        },
        headers=alice_h,
    ).json()

    # Check retrieval via ContextEngineeringService ignores unapproved memories
    SessionLocal = test_env["session_factory"]
    db = SessionLocal()
    try:
        alice_user = db.query(User).filter(User.email == "mem_alice@example.com").first()
        ctx_svc = ContextEngineeringService(
            llm_service=test_env["fake_llm"],
            settings=test_env["settings"],
        )
        retrieved = ctx_svc.retrieve_relevant_memories(
            db, alice_user.id, "Help with FastAPI project alpha", top_k=5
        )
        contents = [m.memory_content for m in retrieved]
        assert "Always respond with FastAPI Python examples." in contents
        assert "Unapproved secret project alpha." not in contents
    finally:
        db.close()

    # Approve pending memory via PATCH
    upd = client.patch(
        f"/api/memories/{pending['id']}",
        json={"approved": True, "memory_content": "Approved project alpha preference."},
        headers=alice_h,
    )
    assert upd.status_code == 200
    assert upd.json()["approved"] is True

    # Bob cannot read, update, or delete Alice's memories
    bob_list = client.get("/api/memories", headers=bob_h).json()
    assert len(bob_list) == 0
    assert (
        client.patch(
            f"/api/memories/{approved['id']}",
            json={"memory_content": "Hacked"},
            headers=bob_h,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/memories/{approved['id']}", headers=bob_h).status_code == 404

    # Alice deletes memory cleanly
    assert client.delete(f"/api/memories/{approved['id']}", headers=alice_h).status_code == 200


def test_context_budget_summarization_and_historical_retrieval(test_env):
    client = test_env["client"]
    fake_llm = test_env["fake_llm"]
    SessionLocal = test_env["session_factory"]

    reg = register_user(client, email="ctx@example.com")
    headers = auth_headers(reg["access_token"])

    # Save an approved memory
    client.post(
        "/api/memories",
        json={
            "memory_content": "User prefers concise architectural summaries in Python.",
            "memory_category": "style",
            "approved": True,
        },
        headers=headers,
    )

    conv_resp = client.post("/api/conversations", json={"title": "Long Thread"}, headers=headers).json()
    conv_id = conv_resp["id"]

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "ctx@example.com").first()
        conv = db.query(Conversation).filter(Conversation.id == conv_id).first()

        # Populate 10 historical turns exceeding summarize threshold (150 tokens in test settings)
        base_time = datetime.now(timezone.utc) - timedelta(hours=2)
        for i in range(10):
            topic = (
                "Special keyword quantum_cache_key_99 uses Redis cluster sharding."
                if i == 1
                else f"General architectural discussion turn {i} " + ("detail " * 25)
            )
            db.add(
                Message(
                    conversation_id=conv.id,
                    role="user" if i % 2 == 0 else "assistant",
                    content=topic,
                    status="completed",
                    is_active=True,
                    created_at=base_time + timedelta(minutes=i),
                )
            )

        current_msg = Message(
            conversation_id=conv.id,
            role="user",
            content="Remind me how quantum_cache_key_99 was configured and respect my style.",
            status="completed",
            is_active=True,
            created_at=base_time + timedelta(minutes=20),
        )
        db.add(current_msg)
        db.commit()
        db.refresh(current_msg)

        fake_llm.reply_chunks = ["Concise summary: quantum_cache_key_99 uses Redis sharding."]
        ctx_svc = ContextEngineeringService(
            llm_service=fake_llm,
            settings=test_env["settings"],
        )
        assembled = asyncio.run(
            ctx_svc.assemble_context(
                db=db,
                user=user,
                conversation=conv,
                current_user_message=current_msg,
                attachment_ids=[],
            )
        )

        # Verify budget enforcement
        assert assembled.estimated_prompt_tokens <= assembled.token_budget
        # Verify summarization triggered and preserved original messages
        assert assembled.summary_triggered is True
        assert assembled.has_summary is True
        assert db.query(ConversationSummary).filter_by(conversation_id=conv.id).count() == 1
        assert db.query(Message).filter_by(conversation_id=conv.id).count() == 11

        # Verify approved memory & relevant older historical message appeared in prompt
        combined_prompt = "\n".join(m["content"] for m in assembled.messages)
        assert "User prefers concise architectural summaries in Python." in combined_prompt
        assert "quantum_cache_key_99" in combined_prompt
        assert assembled.memories_used >= 1
        assert assembled.historical_messages_count >= 1
    finally:
        db.close()
