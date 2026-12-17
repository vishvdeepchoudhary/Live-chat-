"""In-memory WebSocket connection manager scoped by chat room."""

from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket


@dataclass
class ConnectionInfo:
    """Tracks an active WebSocket connection and its display username."""

    websocket: WebSocket
    username: str


class ConnectionManager:
    """Manages active WebSocket clients grouped by room_id."""

    def __init__(self) -> None:
        self.rooms: dict[str, list[ConnectionInfo]] = {}

    async def connect(
        self, room_id: str, websocket: WebSocket, username: str
    ) -> None:
        """Accept a WebSocket connection and register it in the room."""
        await websocket.accept()
        self.rooms.setdefault(room_id, []).append(
            ConnectionInfo(websocket=websocket, username=username)
        )

    def disconnect(self, room_id: str, websocket: WebSocket) -> str | None:
        """Remove a WebSocket from a room and return its username if present."""
        connections = self.rooms.get(room_id)
        if not connections:
            return None

        removed_username: str | None = None
        remaining: list[ConnectionInfo] = []
        for conn in connections:
            if conn.websocket is websocket:
                removed_username = conn.username
            else:
                remaining.append(conn)

        if remaining:
            self.rooms[room_id] = remaining
        else:
            self.rooms.pop(room_id, None)

        return removed_username

    def active_users(self, room_id: str) -> list[str]:
        """Return unique usernames currently connected to a room."""
        seen: set[str] = set()
        users: list[str] = []
        for conn in self.rooms.get(room_id, []):
            if conn.username not in seen:
                seen.add(conn.username)
                users.append(conn.username)
        return users

    async def broadcast(self, room_id: str, payload: dict[str, Any]) -> None:
        """Send a JSON event to all clients in a room, pruning dead sockets."""
        connections = list(self.rooms.get(room_id, []))
        dead_sockets: list[WebSocket] = []

        for conn in connections:
            try:
                await conn.websocket.send_json(payload)
            except Exception:
                dead_sockets.append(conn.websocket)

        for ws in dead_sockets:
            self.disconnect(room_id, ws)
