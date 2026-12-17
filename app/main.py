"""FastAPI application entrypoint with REST and WebSocket endpoints."""

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from pydantic import ValidationError

from app.config import resolve_database_path, settings
from app.connection_manager import ConnectionManager
from app.database import ChatDatabase
from app.models import IncomingMessage, RoomHistoryResponse, RoomSummary

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app(db_path: str | None = None) -> FastAPI:
    """Create and configure a FastAPI chat application instance."""
    resolved_db_path = resolve_database_path(db_path or settings.database_path)
    init_lock: asyncio.Lock | None = None

    async def ensure_state() -> tuple[ChatDatabase, ConnectionManager]:
        nonlocal init_lock
        if hasattr(app.state, "db") and hasattr(app.state, "manager"):
            return app.state.db, app.state.manager
        if init_lock is None:
            init_lock = asyncio.Lock()
        async with init_lock:
            if not hasattr(app.state, "manager"):
                app.state.manager = ConnectionManager()
            if not hasattr(app.state, "db"):
                db = ChatDatabase(resolved_db_path)
                await db.connect()
                app.state.db = db
            return app.state.db, app.state.manager

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db, _ = await ensure_state()
        try:
            yield
        finally:
            await db.close()

    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    @app.get("/", include_in_schema=False)
    async def serve_client() -> FileResponse:
        """Serve the minimal browser test client."""
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        """Lightweight liveness check."""
        return {"status": "ok"}

    @app.get("/api/rooms", response_model=list[RoomSummary])
    async def get_rooms() -> list[RoomSummary]:
        """List rooms that have persisted chat history."""
        db, _ = await ensure_state()
        return await db.list_rooms()

    @app.get("/api/rooms/{room_id}/messages", response_model=RoomHistoryResponse)
    async def get_room_messages(
        room_id: str,
        limit: int = Query(default=settings.default_history_limit, ge=1, le=200),
    ) -> RoomHistoryResponse:
        """Fetch recent persisted messages for a room."""
        db, _ = await ensure_state()
        messages = await db.get_recent_messages(room_id.strip(), limit=limit)
        return RoomHistoryResponse(room_id=room_id.strip(), messages=messages)

    @app.websocket("/ws/{room_id}")
    async def chat_websocket(
        websocket: WebSocket,
        room_id: str,
        username: str = Query(default=""),
    ) -> None:
        """Handle real-time WebSocket chat for a specific room."""
        clean_room = room_id.strip()
        clean_user = username.strip()

        if not clean_room or len(clean_room) > 50 or not clean_user or len(clean_user) > 32:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Valid room_id (1-50 chars) and username (1-32 chars) are required.",
            )
            return

        db, manager = await ensure_state()

        await manager.connect(clean_room, websocket, clean_user)

        try:
            history = await db.get_recent_messages(
                clean_room, limit=settings.default_history_limit
            )
            await websocket.send_json(
                {
                    "type": "history",
                    "room_id": clean_room,
                    "messages": [msg.model_dump() for msg in history],
                }
            )

            await manager.broadcast(
                clean_room,
                {
                    "type": "system",
                    "event": "join",
                    "room_id": clean_room,
                    "username": clean_user,
                    "active_users": manager.active_users(clean_room),
                    "message": f"{clean_user} joined #{clean_room}",
                },
            )

            while True:
                raw_text = await websocket.receive_text()
                try:
                    payload = json.loads(raw_text)
                    incoming = IncomingMessage.model_validate(payload)
                except (json.JSONDecodeError, ValidationError):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "detail": "Send JSON with a non-empty 'content' field (max 1000 chars).",
                        }
                    )
                    continue

                content = incoming.content.strip()
                if not content or len(content) > settings.max_message_length:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "detail": f"Message must be 1-{settings.max_message_length} non-whitespace characters.",
                        }
                    )
                    continue

                saved = await db.save_message(clean_room, clean_user, content)
                await manager.broadcast(
                    clean_room,
                    {
                        "type": "message",
                        **saved.model_dump(),
                    },
                )
        except WebSocketDisconnect:
            left_user = manager.disconnect(clean_room, websocket)
            if left_user:
                await manager.broadcast(
                    clean_room,
                    {
                        "type": "system",
                        "event": "leave",
                        "room_id": clean_room,
                        "username": left_user,
                        "active_users": manager.active_users(clean_room),
                        "message": f"{left_user} left #{clean_room}",
                    },
                )

    return app


app = create_app()
