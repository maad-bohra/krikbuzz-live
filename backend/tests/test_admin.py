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
from app.models.match import Innings, Match, MatchInstance
from app.models.user import User


@pytest.fixture
def setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Match(public_id="demo", team_a_id=1, team_b_id=2, current_instance_id=1, status="live"))
        db.add(MatchInstance(id=1, match_id=1, batting_team_id=1, bowling_team_id=2))
        db.add(Innings(id=1, match_instance_id=1, innings_number=1, batting_team_id=1, bowling_team_id=2))
        db.commit()

    def test_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    monkeypatch.setattr("app.api.admin_ops.publish", lambda events: None)
    client = TestClient(app)

    def account(name, admin=False):
        user = {"username": name, "email": f"{name}@example.com", "password": "cricket123"}
        client.post("/api/auth/register", json=user)
        if admin:
            with Session(engine) as db:
                db.query(User).filter_by(username=name).update({"role": "admin"})
                db.commit()
        token = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
        return {"Authorization": f"Bearer {token.json()['access_token']}"}

    yield client, account
    app.dependency_overrides.clear()


def test_fans_are_blocked_from_every_admin_action(setup):
    client, account = setup
    fan = account("fan")
    assert client.post("/api/admin/matches/demo/pause", headers=fan).status_code == 403
    assert client.get("/api/admin/stats", headers=fan).status_code == 403
    assert client.patch("/api/admin/users/1", json={"role": "admin"}, headers=fan).status_code == 403


def test_match_controls_and_reset(setup):
    client, account = setup
    admin = account("boss", admin=True)
    post = lambda path: client.post(f"/api/admin/matches/demo/{path}", headers=admin)  # noqa: E731
    assert post("pause").json()["status"] == "paused"
    assert post("pause").status_code == 409
    assert post("resume").json()["status"] == "live"
    assert post("stop").json()["status"] == "stopped"
    assert post("start").json()["status"] == "live"
    assert post("reset").status_code == 200
    assert [m["instance_status"] for m in client.get("/api/admin/matches", headers=admin).json()] == ["completed"]


def test_create_match_and_role_rules(setup):
    client, account = setup
    admin = account("boss", admin=True)
    new = {"team_a_name": "Lions", "team_a_abbr": "lio", "team_b_name": "Tigers", "team_b_abbr": "tig"}
    assert client.post("/api/admin/matches", json=new, headers=admin).status_code == 201
    assert client.post("/api/admin/matches", json=new, headers=admin).status_code == 409
    fan_id = client.get("/api/admin/users/activity", headers=account("fan"))  # fan token is rejected
    assert fan_id.status_code == 403
    users = client.get("/api/admin/users/activity", headers=admin).json()
    me = next(u for u in users if u["username"] == "boss")
    other = next(u for u in users if u["username"] == "fan")
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "fan"}, headers=admin).status_code == 409
    assert client.patch(f"/api/admin/users/{other['id']}", json={"role": "admin"}, headers=admin).json()["role"] == "admin"
