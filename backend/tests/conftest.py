import os

# Set before the app is imported. Real environment variables beat the .env file,
# so tests never touch your real database, Redis or Groq key.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "test-secret-" * 4
os.environ["GROQ_API_KEY"] = ""
os.environ["VAPID_PUBLIC_KEY"] = ""
os.environ["VAPID_PRIVATE_KEY"] = ""
os.environ["RUN_SIMULATOR"] = "false"

import random
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.services import simulator


@pytest.fixture
def world(monkeypatch):
    """A complete app on an in-memory database, with the real simulator driven by hand."""
    random.seed(11)
    simulator._squads.clear()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def session():
        return Session(engine, expire_on_commit=False)

    def override():
        with session() as db:
            yield db

    with session() as db:
        simulator.ensure_demo(db)
    app.dependency_overrides[get_db] = override
    monkeypatch.setattr("app.websockets.routes.SessionLocal", session)
    client = TestClient(app)

    def tick(times: int = 1):
        for _ in range(times):
            with session() as db:
                simulator.tick(db, "demo")

    def account(name: str) -> dict:
        user = {"username": name, "email": f"{name}@example.com", "password": "cricket123"}
        client.post("/api/auth/register", json=user)
        token = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
        return {"Authorization": f"Bearer {token.json()['access_token']}"}

    yield SimpleNamespace(engine=engine, client=client, tick=tick, account=account, session=session)
    app.dependency_overrides.clear()
