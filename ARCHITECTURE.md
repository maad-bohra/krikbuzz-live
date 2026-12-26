# Architecture

Krikbuzz Live is one FastAPI service (REST + WebSocket + the match simulator), PostgreSQL as the source of truth, Redis for coordination, and a React single-page app.

```mermaid
flowchart LR
  subgraph Server[FastAPI process]
    Sim[Simulator thread] --> Score[Scoring engine]
    API[REST + WebSocket rooms]
    AIJobs[AI and push jobs - thread pool]
  end
  Sim -->|1 save ball + event| DB[(PostgreSQL)]
  Sim -->|2 broadcast after commit| API
  API -->|WebSocket| Fans[React app / PWA]
  Fans -->|REST| API --> DB
  AIJobs -->|facts only| Groq[Groq API]
  AIJobs -->|saved as events| DB
  API -.->|rate limits, AI status, multi-server relay| Redis[(Redis)]
```

With several servers, step 2 goes through Redis pub/sub and a Redis lock keeps one simulator active. With `SINGLE_INSTANCE=true` (the free-hosting setup) events are handed to the sockets in memory.

## Data model
```mermaid
erDiagram
  USERS ||--o{ PREDICTIONS : makes
  USERS ||--o{ CHAT_MESSAGES : sends
  USERS ||--o{ PUSH_SUBSCRIPTIONS : owns
  TEAMS ||--o{ PLAYERS : has
  MATCHES ||--o{ MATCH_INSTANCES : "one per match cycle"
  MATCHES ||--o{ MATCH_EVENTS : emits
  MATCH_INSTANCES ||--o{ INNINGS : has
  MATCH_INSTANCES ||--o{ AI_SUMMARIES : has
  INNINGS ||--o{ DELIVERIES : has
  INNINGS ||--o{ PREDICTIONS : "scoped to"
  USERS { int id string username string email string password_hash string role int total_points int token_version }
  MATCHES { string public_id string status int last_sequence int current_instance_id }
  DELIVERIES { int sequence_number int over_number int batter_runs int extra_runs string extra_type bool wicket }
  MATCH_EVENTS { int sequence_number string event_type jsonb payload }
  PREDICTIONS { int target_over string predicted_category string status int points_awarded }
```
Key constraints: `unique(match_id, sequence_number)` on events, `unique(match_instance_id, sequence_number)` on deliveries, and `unique(user_id, match_instance_id, innings_id, target_over)` on predictions. Also `moderation_logs`. Migrations live in `backend/alembic`.

## Key flows
1. **A ball.** Under a row lock on the match, the simulator rebuilds the innings from stored deliveries (so a restart loses nothing), draws a weighted outcome, applies the pure scoring engine, saves the delivery and its numbered event, settles any predictions if an over ended, and commits. Only then is the event broadcast.
2. **Reconnect.** The client sends `?since=N`. The server joins the live room first, reads events after N from the database, sends them in order, then skips live duplicates. Too far behind (over 500) or a history gap means a fresh snapshot.
3. **Predictions.** A prediction is accepted only for the next over that has not started. The check runs while the match row is locked, so the simulator cannot bowl in between. A database constraint stops duplicates and only `pending` rows are ever scored, so points are awarded once.
4. **Chat.** Clean text, rate limit (5 per 10 s), word rules, AI check, then saved as a numbered event so chat replays like everything else.
5. **AI.** The backend builds the facts from the database. The model only phrases them. Output containing a number that was not in the facts is discarded, and every feature has a non-AI fallback. AI text never changes a score.

## Trade-offs
| Choice | Why | Cost |
|---|---|---|
| Every change is a numbered event saved before it is sent | Gap-free replay and one code path for ball, chat, AI and prediction events | The match row is locked briefly by chat, predictions and the simulator |
| Simulator inside the API process | One free service can run everything | A restart pauses the match for a moment; it resumes from the database |
| In-memory broadcast when `SINGLE_INSTANCE=true` | Fewer Redis commands, one less hop | Only one server; use Redis mode to scale out |
| Rebuild innings state from deliveries each ball | Crash-safe, no cache to go stale | Up to 120 rows read per ball |
| Pages poll every 5 to 15 s except the live feed | Simple | Database load grows with viewers |
| Sync SQLAlchemy in FastAPI's thread pool | Simple, safe | Pool size caps database concurrency |
| JWT with a per-user `token_version` | Logout and role changes take effect at once | One database read per request |
| AI moderation approves when AI is down | Chat stays up | Word rules are the only filter then |
| Fixed-window rate limit | One Redis counter | Bursts at window edges |

## What breaks first at 100,000 fans
1. **Database reads from polling.** Fix: push updates over WebSockets, cache the scoreboard in Redis, serve shared data from a CDN.
2. **One process sending to every socket.** Fix: several servers behind Redis pub/sub (supported now).
3. **Reconnect storms and the shared match lock.** Fix: serve snapshots from cache and move chat to its own service.
