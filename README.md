# Krikbuzz Live

A real-time cricket match centre. A backend simulator bowls a T20 match ball by ball, and fans watch it live, predict overs, chat, and ask an AI assistant about the match. No external cricket API is used.

**Live app:** _paste your Vercel link here_ · **API docs:** https://krikbuzz-api-a0uq.onrender.com/docs · **Design notes:** [ARCHITECTURE.md](ARCHITECTURE.md)

## Features
- Secure auth (Argon2 passwords, JWT, fan and admin roles enforced on the server)
- Ball-by-ball simulator with correct cricket rules, innings, targets and results
- Live scoreboard, commentary, scorecards, statistics and charts
- Over-prediction game with locking, scoring and a leaderboard
- Fan chat with rate limit and moderation (word rules plus AI)
- AI commentary, summaries and "Ask the match" assistant (typed or voice), all grounded in match data
- Admin dashboard: match controls, users, chat moderation, system health
- Installable PWA with an offline scorecard, and push notifications for wickets

## Test logins
| Role | Email | Password |
|---|---|---|
| Fan | `demo.fan@krikbuzz.dev` | `FanDemo2026` |
| Admin | `demo.admin@krikbuzz.dev` | `AdminDemo2026` |

Created by `python -m app.seed_demo_users` (see `DEPLOY.md`). Anyone who registers gets the fan role. Admin role can only be given by an existing admin or with `python -m app.make_admin`.

## Feature status
| Area | Status | Notes |
|---|---|---|
| Auth, roles | Done | Argon2, JWT with revocation, server-side role checks, tested |
| Simulator and scoring | Done | Pure scoring engine; a test plays a full match and checks the scorecard adds up |
| Realtime, replay | Done | Sequenced events, `?since=` replay, snapshot fallback, load-test script. Local result below; run it against the live link |
| Scorecard, statistics | Done | Charts: runs and wickets per over, score progression. Not built: run-rate, boundary distribution and prediction-accuracy charts |
| Predictions, leaderboard | Done | Locking, scoring, one prediction per over, points awarded once, all tested |
| Fan chat | Done | Rate limit, word rules, AI check (needs `GROQ_API_KEY`), admin removal |
| AI commentary, assistant, summaries | Done, key needed | Without `GROQ_API_KEY` they use fallbacks: template commentary, rule-based answers, statistics summaries. Tested with mocked AI responses |
| Admin dashboard | Done | Match controls, users, chat moderation, system health |
| Bonus: wicket push, offline PWA scorecard, voice assistant | Done | Push and voice confirmed working by the developer; offline mode follows the service-worker design but was only built, not browser-tested |
| Visual redesign | Partial | Header, login, register, home and live page match the supplied designs. Scorecard, statistics, predictions, leaderboard and admin pages still use the earlier styling |
| Frontend unit and end-to-end tests | Not done | Backend and whole-system tests are done |
| Match picker | Not done | The UI shows the `demo` match; admins can create others through the API and dashboard |

## Spec compliance
All endpoints in the original contract exist: auth, `/api/matches` and `/{id}`, `scoreboard`, `scorecard`, `deliveries`, `statistics`, `events`, `summary`, predictions, leaderboard, chat, `ask`, admin match controls (`POST /api/admin/matches/{id}/start|pause|resume|stop|reset`), `/api/admin/users`, `/api/admin/stats`, `/api/health`, `/api/health/ready` and `WS /ws/matches/{id}`.

Differences from the spec, stated plainly:
- WebSocket events **not** sent: `score_update` (the full score is inside `ball_update`), `prediction_submitted` (predictions stay private until resolved) and `connection_status` (the client shows its own connection state). All others are sent.
- The assistant is not tool or function calling. The backend builds the match facts and puts them in the prompt.
- Admin match controls are one route with an action in the path.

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
`cd backend; pytest` runs 62 tests: auth, scoring rules, statistics, predictions, chat, admin, AI fallbacks, and whole-system tests (a full simulated match with a consistent scorecard, API response shapes, prediction locking and scoring, WebSocket replay). External AI calls are never made in tests. CI runs them on every push (`.github/workflows/ci.yml`).

## Deploy
See `DEPLOY.md` (Neon, Upstash, Render, Vercel).

## AI usage log
**AI inside the product.** Groq, model `openai/gpt-oss-20b` (set with `GROQ_MODEL`; the Llama models are no longer on Groq's production list).
| Feature | When it runs | Guardrails |
|---|---|---|
| Commentary | Wickets and boundaries by default; every ball with `AI_COMMENTARY_MODE=all` | Background thread pool, never blocks the simulator. Facts only. Dropped if it contains a number not in the facts. Template commentary always exists |
| Assistant | When a fan asks (5 per minute) | Answers only from backend match data. Question treated as untrusted text. Answers with unknown numbers are replaced by rule-based answers. Refuses what is not in the data |
| Summaries | End of each innings and match | Built from stored statistics. Cached in the database. Falls back to a plain statistics summary |
| Chat moderation | Each message, after the word rules | Approves if the AI is unavailable, because the word rules already ran |

Data sent to Groq: the match facts above, and chat text for moderation. API keys are environment variables and are never logged.

**AI used to build this project.** _Edit this paragraph so it is true for you before submitting._ The application code, tests, deployment files and documentation were written with Claude (Anthropic) in a step-by-step chat. The developer ran every step, reported errors and test results, chose features and supplied the visual designs. Claude also ran the backend tests and the frontend build in its own environment, found and fixed a shared `ForeignKey` bug and a wrong test expectation, and checked key libraries before use. Not verified by anyone: live Groq output quality, because it depends on the API key.

## Future improvements
More bowling and fielding rules (run-outs, byes), a match picker for many live matches, Playwright and Vitest suites, push for prediction results, Redis-backed connection counts across servers.
