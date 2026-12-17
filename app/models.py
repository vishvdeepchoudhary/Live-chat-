"""Pydantic schemas for REST responses and WebSocket payloads."""

from pydantic import BaseModel, Field


class MessageRecord(BaseModel):
    """Persisted chat message returned by REST and WebSocket endpoints."""

    id: int
    room_id: str
    sender: str
    content: str
    created_at: str


class RoomSummary(BaseModel):
    """Summary metadata for a chat room with persisted messages."""

    room_id: str
    message_count: int
    last_message_at: str | None = None


class RoomHistoryResponse(BaseModel):
    """Response model for paginated room message history."""

    room_id: str
    messages: list[MessageRecord]


class IncomingMessage(BaseModel):
    """Payload expected from a client over a WebSocket connection."""

    content: str = Field(..., min_length=1, max_length=1000)
