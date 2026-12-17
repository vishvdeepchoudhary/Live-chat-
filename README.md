# Real-Time Chat Backend (FastAPI + WebSockets + SQLite)

A clean, production-inspired **real-time chat backend** built in Python with **FastAPI**, **WebSockets**, and **async SQLite** (`aiosqlite`). Designed as a staged fresher portfolio project with clear architecture, documented trade-offs ([DECISIONS.md](DECISIONS.md)), and a self-guided extension roadmap ([ROADMAP.md](ROADMAP.md)).

## Features (Included in Starter)

- **Room-based real-time messaging** over WebSockets (`/ws/{room_id}?username=...`)
- **Persistent message history** stored in SQLite and loaded on join
- **Join / leave system notifications** and live active-user list per room
- **REST API** for listing rooms and fetching paginated message history (`/api/rooms`, `/api/rooms/{room_id}/messages`)
- **Built-in browser test client** at `http://127.0.0.1:8000/` so you can open two tabs and test immediately
- **Automated tests** using `pytest` and FastAPI's `TestClient`

## Project Structure

```text
Python_project/
├── app/
│   ├── __init__.py
│   ├── main.py                # FastAPI app, REST routes, and WebSocket endpoint
│   ├── config.py              # Environment-based configuration
│   ├── database.py            # Async SQLite schema & queries
│   ├── models.py              # Pydantic request/response & event schemas
│   └── connection_manager.py  # Room-aware WebSocket connection manager
├── static/
│   └── index.html             # Minimal browser test client
├── tests/
│   └── test_chat.py           # REST + WebSocket integration tests
├── DECISIONS.md               # Architecture Decision Records (great for interviews!)
├── ROADMAP.md                 # Staged build & extension roadmap (Stage 0 → Stage 5)
├── requirements.txt
├── .env.example
└── .gitignore
```

## Quick Start

1. **Create and activate a virtual environment** (requires Python 3.10+):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the server:**
   ```powershell
   uvicorn app.main:app --reload
   ```

4. **Try it out:**
   - Open `http://127.0.0.1:8000/` in **two browser tabs** with different usernames and the same room name to chat in real time.
   - Explore interactive API docs at `http://127.0.0.1:8000/docs`.

5. **Run tests:**
   ```powershell
   pytest -v
   ```

## Learning Next Steps

Read [ROADMAP.md](ROADMAP.md) to work through the next stages (JWT authentication, cursor pagination, rate limiting, and scaling with Redis Pub/Sub) and log every architectural choice you make in [DECISIONS.md](DECISIONS.md).
