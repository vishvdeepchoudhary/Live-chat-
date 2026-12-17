# Architecture & Design Decisions

Keep this file updated as you extend the project. In backend interviews, explaining **why** you chose an approach—and what trade-offs you accepted—matters just as much as the code itself.

---

## ADR-001: WebSockets over HTTP Long Polling or SSE

- **Context:** A chat backend needs low-latency, bidirectional communication so clients can both send messages and receive broadcasts immediately.
- **Decision:** Use **WebSockets** via FastAPI/Starlette (`/ws/{room_id}`).
- **Trade-offs:**
  - *HTTP Polling* is simple and stateless, but wastes bandwidth and adds latency.
  - *Server-Sent Events (SSE)* is great for one-way server-to-client streams, but clients still need separate HTTP `POST` requests to send messages.
  - *WebSockets* keep a persistent full-duplex TCP connection, requiring careful lifecycle management (disconnect cleanup, heartbeats) and stateful connection tracking.

## ADR-002: FastAPI + Asyncio (`aiosqlite`) for Concurrency

- **Context:** Chat servers spend most of their time waiting on network I/O (open sockets, database reads/writes) rather than heavy CPU work.
- **Decision:** Use **FastAPI** (ASGI) with `async/await` and `aiosqlite`.
- **Trade-offs:**
  - Synchronous frameworks/drivers (like standard `sqlite3` inside `async def` routes) would block the event loop and stall all connected WebSocket clients under load.
  - `aiosqlite` keeps database operations non-blocking on the event loop. For multi-writer production workloads, migrating the repository layer to PostgreSQL (`asyncpg` / SQLAlchemy async) is straightforward.

## ADR-003: In-Memory `ConnectionManager` for MVP (vs. Redis Pub/Sub)

- **Context:** When a message arrives in a room, the server must fan it out to every socket currently subscribed to that room.
- **Decision:** Store active `room_id -> list[Connection]` mappings in an in-memory `ConnectionManager` for Stage 1–3.
- **Trade-offs:**
  - *Pros:* Zero external infrastructure needed to run locally; simple to reason about and test.
  - *Cons (Scaling limit):* Only works for a **single server process**. If you run 2+ Uvicorn workers or multiple containers behind a load balancer, a user connected to Server A will not receive messages sent to Server B.
  - *Future upgrade (Stage 4):* Publish room events to **Redis Pub/Sub** (or Redis Streams) so every worker receives events and forwards them to its locally connected sockets.

## ADR-004: Structured JSON Event Envelope

- **Context:** Clients need to distinguish between chat messages, history replays, system join/leave notices, and validation errors.
- **Decision:** Wrap all WebSocket payloads in a typed envelope (`{"type": "...", ...}`).
- **Trade-offs:** Slightly larger payloads than raw strings, but prevents fragile client parsing and makes adding new event types (e.g., `typing`, `read_receipt`) backward-compatible.

---

## Template for Your Next Decisions

Copy this template whenever you solve a new stage from [ROADMAP.md](ROADMAP.md):

```markdown
## ADR-00X: <Short Title>

- **Context:** What problem are you solving?
- **Decision:** What did you choose?
- **Alternatives considered:** What else could you have used?
- **Trade-offs:** What did you gain and what did you give up?
```
