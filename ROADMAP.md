# Build Roadmap: Real-Time Chat Backend

This starter gives you a clean, working foundation (Stages 0–2). Work through Stages 3–5 yourself using the hints below, and log every design choice in [DECISIONS.md](DECISIONS.md).

---

## Stage 0: Project Setup & Foundations *(Included)*
- Clean modular package (`app/config.py`, `app/models.py`, `app/database.py`, `app/connection_manager.py`, `app/main.py`)
- Virtual environment + pinned dependencies (`requirements.txt`)
- Automated test setup (`tests/test_chat.py`)

## Stage 1: Core WebSocket Server & Room Fan-Out *(Included)*
- `/ws/{room_id}?username=...` WebSocket endpoint
- Room-scoped `ConnectionManager` supporting multiple rooms and safe cleanup of disconnected sockets
- Broadcast join/leave system events and active user lists

## Stage 2: Persistence & History API *(Included)*
- Async SQLite (`aiosqlite`) persistence for rooms and messages
- Replay recent history on WebSocket connect
- REST endpoint `GET /api/rooms/{room_id}/messages`

---

## Stage 3: Authentication & Security Hardening *(Your Turn)*
**Goal:** Stop trusting `?username=` query parameters; verify identity securely.

- **Hints:**
  1. Add `POST /api/auth/register` and `POST /api/auth/login` returning a signed JWT (use `pyjwt` or `python-jose` + `passlib`/`bcrypt`).
  2. Pass the token during the WebSocket handshake (e.g., query param `?token=...` or `Sec-WebSocket-Protocol` header—note why browsers can't easily set custom `Authorization` headers on `new WebSocket(...)`).
  3. Reject invalid/expired tokens with WebSocket close code `1008` (Policy Violation) *before* or *right after* handshake.
  4. Validate message length and sanitize/escape content on clients to prevent XSS.
- **Interview question to answer in `DECISIONS.md`:** Why can't browser `WebSocket` APIs send custom `Authorization: Bearer ...` headers, and what are the security trade-offs of `?token=` in URLs?

## Stage 4: Horizontal Scaling with Redis Pub/Sub *(Your Turn)*
**Goal:** Make chat work across multiple server workers (`uvicorn app.main:app --workers 4`).

- **Hints:**
  1. Run Redis locally (Docker or Memurai/WSL).
  2. When a WebSocket receives a message, save it to the DB and `PUBLISH` it to Redis channel `room:{room_id}` instead of only broadcasting locally.
  3. Run a background `asyncio.Task` per subscribed room (or one multiplexed subscriber) that listens to Redis and forwards messages to local sockets in `ConnectionManager`.
  4. Handle deduplication or ordering edge cases.
- **Interview question to answer in `DECISIONS.md`:** What are the trade-offs between **Redis Pub/Sub** (at-most-once delivery) vs **Redis Streams / Kafka** (durable log, consumer groups) for chat fan-out?

## Stage 5: Production Polish *(Your Turn)*
**Goal:** Make the backend resilient under real-world traffic.

- **Hints:**
  1. **Cursor pagination** (`?before_id=123&limit=50`) instead of `OFFSET` pagination for message history (explain why `OFFSET` breaks when new messages arrive!).
  2. **Rate limiting** per user/connection (e.g., token bucket: max 5 messages per 10 seconds) so one user can't flood a room.
  3. **Heartbeats (ping/pong)** to detect half-open TCP connections when clients drop offline silently.
  4. **Typing indicators & presence** (`{"type": "typing"}` events that broadcast without saving to DB).
  5. **Containerize** with a `Dockerfile` + `docker-compose.yml` (FastAPI + Postgres + Redis).
