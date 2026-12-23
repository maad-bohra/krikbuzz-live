# Krikbuzz Live

A real-time cricket match centre. A backend simulator bowls a T20 match ball by ball, and fans watch it live, predict overs, chat, and ask an AI assistant about the match. No external cricket API is used.

**Live app:** _add your Vercel link here_ · **API docs:** _your-api.onrender.com/docs_

## Features
- Secure auth (Argon2 passwords, JWT, fan and admin roles enforced on the server)
- Ball-by-ball simulator with correct cricket rules, innings, targets and results
- Live scoreboard, commentary, scorecards, statistics and charts
- Over-prediction game with locking, scoring and a leaderboard
- Fan chat with rate limit and moderation (word rules plus AI)
- AI commentary, summaries and "Ask the match" assistant (typed or voice), all grounded in match data
- Admin dashboard: match controls, users, chat moderation, system health
- Installable PWA with an offline scorecard, and push notifications for wickets

## Architecture
```mermaid
flowchart LR
  Sim[Simulator thread] -->|1. save ball + event| DB[(PostgreSQL)]
  Sim -->|2. publish after commit| Redis[(Redis pub/sub)]
  Redis --> API[FastAPI WebSocket rooms]
  API -->|WebSocket| Fans[React app / PWA]
  Fans -->|REST| API
  API --> DB
  Sim -.->|background| AI[Groq]
```
Everything that changes the match is saved as a numbered event **before** it is broadcast. PostgreSQL is the source of truth, Redis only carries messages, locks and rate limits.

## How a reconnecting fan gets missed balls
The client remembers the last sequence number it processed and reconnects to `/ws/matches/demo?since=N` with exponential backoff. The server joins the live feed first, then reads events after N from the database in order and sends them, skipping any duplicates that arrive from the live feed, so there is no gap. If the fan is too far behind (over 500 events) or history is incomplete, they get a fresh `match_snapshot`. The client also reconnects by itself if it sees a sequence gap.

## How the AI is kept from inventing stats
The model never writes scores. The backend builds the facts from the database, the prompt says to use only those facts, and user questions are wrapped as untrusted text. Commentary, summaries and answers that contain a number not in the facts are discarded, and every feature has a non-AI fallback (template commentary, statistics summary, rule-based answers). AI output never changes official scores.

## Measured realtime result (local, 50 clients, 60 s)
50/50 connected, max latency 78 ms, fan-out spread 19 ms, 0 missing, 0 duplicate, 0 out of order, 5/5 clients recovered after dropping off. _Add your deployed-link result here._ Run it with `python loadtest/ws_load_test.py --url wss://<api>/ws/matches/demo --clients 50 --duration 120`.

## What breaks first at 100,000 fans
1. **The database, through polling.** Several pages poll every few seconds and recompute from stored balls. Fix: push updates over the WebSocket, cache the scoreboard in Redis, serve shared data from a CDN.
2. **One process fanning out to every socket.** Fix: more API instances behind Redis pub/sub (already supported).
3. **Reconnect storms and the match-row lock** shared by chat, predictions and the simulator. Fix: move chat to its own service and batch events.

## Run locally (Windows PowerShell)
```powershell
docker compose up -d
cd backend; python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt; Copy-Item .env.example .env   # fill in JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload --reload-dir app                  # with RUN_SIMULATOR=true in .env
cd ..\frontend; npm install; npm run dev
```
Make an admin: `python -m app.make_admin you@example.com`. Web push keys: `python -m app.make_vapid`.

## Environment variables
See `backend/.env.example` and `frontend/.env.example`. Secrets (`JWT_SECRET_KEY`, `GROQ_API_KEY`, `VAPID_PRIVATE_KEY`, database and Redis URLs) are never committed. Without `GROQ_API_KEY` the AI features use their fallbacks.

## API
Interactive docs at `/docs`. Main groups: `/api/auth`, `/api/matches/{id}` (`scoreboard`, `scorecard`, `statistics`, `deliveries`, `predictions`, `chat`, `ask`, `summary`), `/api/leaderboard`, `/api/admin`, `/api/push`, `/api/health`.

## WebSocket
`WS /ws/matches/{id}?since=N`. Every message is `{type, match_id, match_instance_id, sequence, timestamp, data}`. Types: `match_snapshot`, `ball_update`, `over_completed`, `innings_completed`, `match_started`, `match_completed`, `match_paused`, `prediction_result`, `leaderboard_update`, `chat_message`, `chat_message_deleted`, `ai_commentary`, `match_summary`.

## Database
```mermaid
erDiagram
  USERS ||--o{ PREDICTIONS : makes
  USERS ||--o{ CHAT_MESSAGES : sends
  MATCHES ||--o{ MATCH_INSTANCES : runs
  MATCH_INSTANCES ||--o{ INNINGS : has
  INNINGS ||--o{ DELIVERIES : has
  MATCHES ||--o{ MATCH_EVENTS : emits
  TEAMS ||--o{ PLAYERS : has
```
Also: `ai_summaries`, `moderation_logs`, `push_subscriptions`. Migrations are in `backend/alembic` and never drop tables.

## Tests
`cd backend; pytest` runs 58 tests: auth, scoring rules, statistics, predictions, chat, admin, AI fallbacks, and whole-system tests (a full simulated match with a consistent scorecard, API response shapes, prediction locking and scoring, WebSocket replay). External AI calls are never made in tests. CI runs them on every push (`.github/workflows/ci.yml`).

## Deploy
See `DEPLOY.md` (Neon, Upstash, Render, Vercel).

## Future improvements
More bowling and fielding rules (run-outs, byes), a match picker for many live matches, Playwright and Vitest suites, push for prediction results, Redis-backed connection counts across servers.
