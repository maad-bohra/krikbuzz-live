import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "test-secret-" * 4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.database import get_db
from app.main import app

USER = {"username": "asha", "email": "asha@example.com", "password": "cricket123"}


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def test_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(client):
    client.post("/api/auth/register", json=USER)
    response = client.post("/api/auth/login", json=USER | {"username": None})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_register_and_duplicate(client):
    first = client.post("/api/auth/register", json=USER)
    assert first.status_code == 201 and first.json()["role"] == "fan"
    assert client.post("/api/auth/register", json=USER).status_code == 409


@pytest.mark.parametrize("change", [{"email": "bad"}, {"password": "short"}, {"role": "admin"}])
def test_invalid_registration(client, change):
    assert client.post("/api/auth/register", json=USER | change).status_code == 422


def test_wrong_password(client):
    client.post("/api/auth/register", json=USER)
    body = {"email": USER["email"], "password": "wrong123456"}
    assert client.post("/api/auth/login", json=body).status_code == 401


def test_fan_blocked_from_admin_and_logout(client):
    headers = login(client)
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401
