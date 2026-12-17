"""Integration tests for REST and WebSocket chat endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import resolve_database_path
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_chat.db"
    app = create_app(db_path=str(db_file))
    with TestClient(app) as test_client:
        yield test_client


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_websocket_rejects_empty_username(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/general?username=   "):
            pass
    assert exc_info.value.code == 1008


def test_room_broadcast_persistence_and_isolation(client: TestClient) -> None:
    with client.websocket_connect("/ws/general?username=alice") as ws_alice:
        # Initial history + join event for Alice
        alice_history = ws_alice.receive_json()
        assert alice_history == {"type": "history", "room_id": "general", "messages": []}

        alice_join = ws_alice.receive_json()
        assert alice_join["type"] == "system"
        assert alice_join["event"] == "join"
        assert alice_join["active_users"] == ["alice"]

        with (
            client.websocket_connect("/ws/general?username=bob") as ws_bob,
            client.websocket_connect("/ws/random?username=carol") as ws_carol,
        ):
            bob_history = ws_bob.receive_json()
            assert bob_history["type"] == "history"
            assert bob_history["messages"] == []

            # Both Alice and Bob receive Bob's join notification
            alice_sees_bob = ws_alice.receive_json()
            bob_join = ws_bob.receive_json()
            assert alice_sees_bob["active_users"] == ["alice", "bob"]
            assert bob_join["active_users"] == ["alice", "bob"]

            # Carol joins a separate room
            _ = ws_carol.receive_json()  # history
            carol_join = ws_carol.receive_json()
            assert carol_join["room_id"] == "random"
            assert carol_join["active_users"] == ["carol"]

            # Alice sends a chat message to #general
            ws_alice.send_json({"content": "Hello Bob!"})
            alice_msg = ws_alice.receive_json()
            bob_msg = ws_bob.receive_json()

            assert alice_msg["type"] == "message"
            assert alice_msg["sender"] == "alice"
            assert alice_msg["content"] == "Hello Bob!"
            assert bob_msg["id"] == alice_msg["id"]

            # Carol sends a message in #random; Alice/Bob must not receive it
            ws_carol.send_json({"content": "Anyone in random?"})
            carol_msg = ws_carol.receive_json()
            assert carol_msg["room_id"] == "random"
            assert carol_msg["sender"] == "carol"

        # After Bob leaves, Alice receives leave notification
        leave_event = ws_alice.receive_json()
        assert leave_event["type"] == "system"
        assert leave_event["event"] == "leave"
        assert leave_event["username"] == "bob"
        assert leave_event["active_users"] == ["alice"]

    # REST endpoints reflect persisted messages and room summaries
    rooms_res = client.get("/api/rooms")
    assert rooms_res.status_code == 200
    rooms = {r["room_id"]: r for r in rooms_res.json()}
    assert rooms["general"]["message_count"] == 1
    assert rooms["random"]["message_count"] == 1

    history_res = client.get("/api/rooms/general/messages")
    assert history_res.status_code == 200
    payload = history_res.json()
    assert payload["room_id"] == "general"
    assert len(payload["messages"]) == 1
    assert payload["messages"][0]["content"] == "Hello Bob!"

    # A new client connecting later receives persisted history
    with client.websocket_connect("/ws/general?username=dave") as ws_dave:
        dave_history = ws_dave.receive_json()
        assert dave_history["type"] == "history"
        assert len(dave_history["messages"]) == 1
        assert dave_history["messages"][0]["content"] == "Hello Bob!"


def test_invalid_websocket_payload_returns_error_without_disconnect(
    client: TestClient,
) -> None:
    with client.websocket_connect("/ws/general?username=alice") as ws:
        _ = ws.receive_json()  # history
        _ = ws.receive_json()  # join

        ws.send_text("not-json")
        err = ws.receive_json()
        assert err["type"] == "error"

        # Connection stays open and still accepts valid messages
        ws.send_json({"content": "Recovered!"})
        msg = ws.receive_json()
        assert msg["type"] == "message"
        assert msg["content"] == "Recovered!"


def test_serve_index_page(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Real-Time Chat Backend" in response.text


def test_resolve_database_path_for_vercel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    assert resolve_database_path("chat.db") == "/tmp/chat.db"
    assert resolve_database_path("/tmp/custom.db") == "/tmp/custom.db"
    assert resolve_database_path(":memory:") == ":memory:"

    monkeypatch.delenv("VERCEL")
    assert resolve_database_path("chat.db") == "chat.db"


def test_lazy_state_initialization_without_lifespan(tmp_path: Path) -> None:
    import asyncio

    db_file = tmp_path / "nested" / "lazy_chat.db"
    app = create_app(db_path=str(db_file))
    client = TestClient(app)
    res = client.get("/api/rooms")
    assert res.status_code == 200
    assert res.json() == []
    assert db_file.exists()
    asyncio.run(app.state.db.close())
