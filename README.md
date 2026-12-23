# Krikbuzz Live: Part 1, Step A (setup and login)

## Run it (Windows PowerShell, from the project folder)
    docker compose up -d
    cd backend
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    Copy-Item .env.example .env
    python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into JWT_SECRET_KEY in .env
    alembic upgrade head
    uvicorn app.main:app --reload

Open http://localhost:8000/docs. `/api/health/ready` should show database and redis as "ok".

## Test (no Docker needed)
    pytest

Make an admin (after registering): `python -m app.make_admin you@example.com`

## How it works
- `core/` settings, password hashing, tokens and role checks.
- `api/` routes only. `models/` database tables. `schemas/` input and output rules.
- Passwords are stored as Argon2 hashes. Everyone registers as a fan.
- Logout raises the user's `token_version`, so old tokens stop working (on all devices).

## Common errors
- *Running scripts is disabled*: run `Set-ExecutionPolicy -Scope Process Bypass`, then activate again.
- *Connection refused*: start Docker Desktop and run `docker compose up -d`.
- *Port 5432 in use*: change the mapping to "5433:5432" and use 5433 in DATABASE_URL.
