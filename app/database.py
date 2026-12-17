"""Async SQLite persistence layer for chat rooms and messages."""

from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from app.models import MessageRecord, RoomSummary


class ChatDatabase:
    """Async repository wrapping SQLite operations via aiosqlite."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Open the database connection and ensure required tables exist."""
        if self._conn is not None:
            return
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        if self.db_path != ":memory:":
            try:
                await self._conn.execute("PRAGMA journal_mode=WAL;")
            except aiosqlite.Error:
                # Serverless / tmpfs mounts may disallow WAL; fall back to default journal mode.
                pass
        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        await self._conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_messages_room_id
            ON messages (room_id, id DESC);
            """
        )
        await self._conn.commit()

    async def close(self) -> None:
        """Close the database connection if open."""
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    def _require_conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected. Call connect() first.")
        return self._conn

    async def save_message(
        self, room_id: str, sender: str, content: str
    ) -> MessageRecord:
        """Persist a chat message and return the stored record."""
        conn = self._require_conn()
        created_at = datetime.now(timezone.utc).isoformat()
        cursor = await conn.execute(
            """
            INSERT INTO messages (room_id, sender, content, created_at)
            VALUES (?, ?, ?, ?);
            """,
            (room_id, sender, content, created_at),
        )
        await conn.commit()
        return MessageRecord(
            id=int(cursor.lastrowid),
            room_id=room_id,
            sender=sender,
            content=content,
            created_at=created_at,
        )

    async def get_recent_messages(
        self, room_id: str, limit: int = 50
    ) -> list[MessageRecord]:
        """Return the latest `limit` messages in chronological order."""
        conn = self._require_conn()
        cursor = await conn.execute(
            """
            SELECT id, room_id, sender, content, created_at
            FROM messages
            WHERE room_id = ?
            ORDER BY id DESC
            LIMIT ?;
            """,
            (room_id, limit),
        )
        rows = await cursor.fetchall()
        # Reverse so callers receive oldest-to-newest for display.
        return [
            MessageRecord(
                id=row["id"],
                room_id=row["room_id"],
                sender=row["sender"],
                content=row["content"],
                created_at=row["created_at"],
            )
            for row in reversed(rows)
        ]

    async def list_rooms(self) -> list[RoomSummary]:
        """List all rooms that have at least one stored message."""
        conn = self._require_conn()
        cursor = await conn.execute(
            """
            SELECT
                room_id,
                COUNT(*) AS message_count,
                MAX(created_at) AS last_message_at
            FROM messages
            GROUP BY room_id
            ORDER BY last_message_at DESC;
            """
        )
        rows = await cursor.fetchall()
        return [
            RoomSummary(
                room_id=row["room_id"],
                message_count=row["message_count"],
                last_message_at=row["last_message_at"],
            )
            for row in rows
        ]
