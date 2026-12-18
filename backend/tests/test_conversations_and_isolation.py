"""Conversation CRUD, editing, branch regeneration, and strict user isolation tests."""

import json

from tests.conftest import auth_headers, register_user


def _parse_sse(raw_text: str):
    events = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_line = "{}"
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_line = line[5:].strip()
        events.append((event_name, json.loads(data_line)))
    return events


def test_conversation_lifecycle_and_search(test_env):
    client = test_env["client"]
    auth = register_user(client, email="conv@example.com")
    headers = auth_headers(auth["access_token"])

    c1 = client.post("/api/conversations", json={"title": "Python Architecture"}, headers=headers)
    assert c1.status_code == 201
    conv_id = c1.json()["id"]

    c2 = client.post("/api/conversations", json={"title": "Design Notes"}, headers=headers)
    assert c2.status_code == 201

    all_convs = client.get("/api/conversations", headers=headers).json()
    assert len(all_convs) == 2

    filtered = client.get("/api/conversations?search=Python", headers=headers).json()
    assert len(filtered) == 1
    assert filtered[0]["id"] == conv_id

    renamed = client.patch(
        f"/api/conversations/{conv_id}",
        json={"title": "FastAPI Architecture"},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "FastAPI Architecture"

    deleted = client.delete(f"/api/conversations/{conv_id}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/conversations/{conv_id}", headers=headers).status_code == 404


def test_edit_message_and_regenerate_branching(test_env):
    client = test_env["client"]
    fake_llm = test_env["fake_llm"]
    auth = register_user(client, email="branch@example.com")
    headers = auth_headers(auth["access_token"])

    # Turn 1 via SSE stream
    fake_llm.reply_chunks = ["First reply."]
    res1 = client.post(
        "/api/chat/stream",
        json={"content": "Tell me about SQLite."},
        headers=headers,
    )
    assert res1.status_code == 200
    events1 = _parse_sse(res1.text)
    done1 = dict(events1)["done"]
    conv_id = done1["conversation_id"]
    user_msg_id = done1["user_message"]["id"]
    assistant_v1_id = done1["assistant_message"]["id"]

    # Regenerate assistant response -> creates branch 1 while preserving v1
    fake_llm.reply_chunks = ["Second regenerated reply."]
    res_regen = client.post(
        "/api/chat/stream",
        json={"conversation_id": conv_id, "regenerate_message_id": assistant_v1_id},
        headers=headers,
    )
    assert res_regen.status_code == 200
    done_regen = dict(_parse_sse(res_regen.text))["done"]
    assistant_v2_id = done_regen["assistant_message"]["id"]
    assert assistant_v2_id != assistant_v1_id
    assert done_regen["assistant_message"]["branch_index"] == 1

    # Active history contains only 1 user + 1 active assistant message (no duplicate active responses)
    active_msgs = client.get(f"/api/conversations/{conv_id}/messages", headers=headers).json()
    assert len(active_msgs) == 2
    assert active_msgs[1]["id"] == assistant_v2_id

    # All history still preserves v1
    all_msgs = client.get(
        f"/api/conversations/{conv_id}/messages?include_superseded=true",
        headers=headers,
    ).json()
    assert len(all_msgs) == 3

    # Switch back to branch v1
    activated = client.post(f"/api/messages/{assistant_v1_id}/activate", headers=headers)
    assert activated.status_code == 200
    active_after_switch = client.get(
        f"/api/conversations/{conv_id}/messages", headers=headers
    ).json()
    assert active_after_switch[1]["id"] == assistant_v1_id

    # Edit user message -> marks previous replies superseded and generates new response
    fake_llm.reply_chunks = ["Reply for edited prompt."]
    res_edit = client.post(
        "/api/chat/stream",
        json={
            "conversation_id": conv_id,
            "edit_message_id": user_msg_id,
            "content": "Tell me about PostgreSQL vs SQLite.",
        },
        headers=headers,
    )
    assert res_edit.status_code == 200
    done_edit = dict(_parse_sse(res_edit.text))["done"]
    assert done_edit["user_message"]["content"] == "Tell me about PostgreSQL vs SQLite."
    assert done_edit["assistant_message"]["content"] == "Reply for edited prompt."

    active_after_edit = client.get(
        f"/api/conversations/{conv_id}/messages", headers=headers
    ).json()
    assert len(active_after_edit) == 2

    # Feedback & non-streaming regenerate
    fb = client.patch(
        f"/api/messages/{done_edit['assistant_message']['id']}/feedback",
        json={"feedback": "up"},
        headers=headers,
    )
    assert fb.status_code == 200
    assert fb.json()["feedback"] == "up"


def test_user_data_isolation_across_conversations_and_messages(test_env):
    client = test_env["client"]
    alice = register_user(client, email="alice_iso@example.com")
    bob = register_user(client, email="bob_iso@example.com")

    alice_h = auth_headers(alice["access_token"])
    bob_h = auth_headers(bob["access_token"])

    conv = client.post("/api/conversations", json={"title": "Alice Secret"}, headers=alice_h).json()
    msg = client.post(
        f"/api/conversations/{conv['id']}/messages",
        json={"content": "Confidential note"},
        headers=alice_h,
    ).json()

    # Bob cannot read, rename, delete, or message Alice's conversation or message
    assert client.get(f"/api/conversations/{conv['id']}", headers=bob_h).status_code == 404
    assert (
        client.patch(
            f"/api/conversations/{conv['id']}",
            json={"title": "Hijacked"},
            headers=bob_h,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/conversations/{conv['id']}", headers=bob_h).status_code == 404
    assert (
        client.patch(
            f"/api/messages/{msg['id']}",
            json={"content": "Tampered"},
            headers=bob_h,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/messages/{msg['id']}", headers=bob_h).status_code == 404
