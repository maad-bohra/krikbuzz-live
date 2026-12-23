import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-" * 4)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.match import Match
from app.services.moderation import check, clean

USER = {"username": "asha", "email": "asha@example.com", "password": "cricket123"}


@pytest.mark.parametrize("text,ok", [
    ("What a shot!", True), ("you idiot", False), ("you are an 1d1ot", False),
    ("I will kill you", False), ("visit http://spam.example", False), ("aaaaaaaaaaaa", False),
    ("buy buy buy buy buy buy", False), ("Run rate is 10.5", True)])
def test_moderation(text, ok):
    assert check(text)[0] is ok


def test_clean_removes_hidden_characters():
    assert clean("  hi\u200b   there\n\n") == "hi there"


@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Match(public_id="demo", team_a_id=1, team_b_id=2, current_instance_id=1))
        db.commit()

    def test_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    monkeypatch.setattr("app.api.chat.allow", lambda user_id: True)
    monkeypatch.setattr("app.api.chat.publish", lambda events: None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(client):
    client.post("/api/auth/register", json=USER)
    token = client.post("/api/auth/login", json={"email": USER["email"], "password": USER["password"]})
    return {"Authorization": f"Bearer {token.json()['access_token']}"}


def test_chat_rules(client, monkeypatch):
    headers = login(client)
    url = "/api/matches/demo/chat"
    sent = client.post(url, json={"message": "  Great over!  "}, headers=headers)
    assert sent.status_code == 201 and sent.json()["message"] == "Great over!"
    assert client.post(url, json={"message": "   "}, headers=headers).status_code == 422
    assert client.post(url, json={"message": "x" * 501}, headers=headers).status_code == 422
    assert client.post(url, json={"message": "hello"}).status_code == 401
    rejected = client.post(url, json={"message": "you idiot"}, headers=headers)
    assert rejected.status_code == 422 and rejected.json()["error"] == "moderation_rejected"
    assert [m["message"] for m in client.get(url).json()["items"]] == ["Great over!"]
    monkeypatch.setattr("app.api.chat.allow", lambda user_id: False)
    assert client.post(url, json={"message": "again"}, headers=headers).status_code == 429
    assert client.delete("/api/admin/chat/1", headers=headers).status_code == 403
