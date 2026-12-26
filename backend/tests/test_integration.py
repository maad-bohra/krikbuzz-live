"""Whole-system tests: the real simulator writes to a database and the real API reads it back."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from datetime import datetime, timezone

from app.core.config import settings
from app.main import app
from app.models.event import MatchEvent
from app.services import redis_service
from app.models.match import Match, MatchInstance
from app.models.user import User

SCOREBOARD_KEYS = {"match_instance_id", "status", "innings", "batting_team", "score", "overs", "crr", "target",
                   "runs_required", "balls_remaining", "rrr", "striker", "non_striker", "bowler",
                   "partnership", "last_six", "result"}


def finish_match(world, limit: int = 700):
    for _ in range(limit):
        world.tick()
        with world.session() as db:
            instance = db.get(MatchInstance, 1)
            if instance and instance.status == "completed":
                return instance
    raise AssertionError("the match never finished")


def test_full_match_scorecard_adds_up(world):
    instance = finish_match(world)
    assert instance.result and instance.target
    with world.session() as db:
        sequences = list(db.scalars(select(MatchEvent.sequence_number).order_by(MatchEvent.sequence_number)))
    assert sequences == list(range(1, len(sequences) + 1))  # no gaps, no repeats

    card = world.client.get("/api/matches/demo/scorecard").json()
    assert [i["innings"] for i in card["innings"]] == [1, 2]
    for innings in card["innings"]:
        total = innings["total"]
        assert sum(b["runs"] for b in innings["batting"]) + innings["extras"]["total"] == total["runs"]
        assert sum(b["runs"] for b in innings["bowling"]) == total["runs"]
        assert sum(b["wickets"] for b in innings["bowling"]) == total["wickets"] == len(innings["fall_of_wickets"])
    assert instance.target == card["innings"][0]["total"]["runs"] + 1


def test_api_contracts(world):
    world.tick(40)
    board = world.client.get("/api/matches/demo/scoreboard").json()
    assert set(board) == SCOREBOARD_KEYS and board["status"] == "live"
    assert isinstance(board["last_six"], list) and len(board["last_six"]) == 6

    first = world.client.get("/api/matches/demo/deliveries?limit=30").json()
    assert len(first["items"]) == 30 and first["next_before"] is not None
    assert {"sequence", "over", "ball", "runs", "wicket", "extra", "commentary"} <= set(first["items"][0])
    second = world.client.get(f"/api/matches/demo/deliveries?limit=30&before={first['next_before']}").json()
    assert max(i["sequence"] for i in second["items"]) < min(i["sequence"] for i in first["items"])

    with world.session() as db:  # an AI comment is saved as an event pointing at its ball
        match = db.scalar(select(Match))
        target = first["items"][3]["sequence"]
        match.last_sequence += 1
        db.add(MatchEvent(match_id=match.id, match_instance_id=1, sequence_number=match.last_sequence,
                          event_type="ai_commentary", payload={"for_sequence": target, "text": "What a shot"},
                          created_at=datetime.now(timezone.utc)))
        db.commit()
    again = world.client.get("/api/matches/demo/deliveries?limit=30").json()["items"]
    assert {i["sequence"]: i["ai"] for i in again}[target] == "What a shot"
    assert sum(1 for i in again if i["ai"]) == 1

    stats = world.client.get("/api/matches/demo/statistics").json()["innings"][0]
    assert stats["runs_per_over"][-1]["cumulative"] == stats["total"]["runs"]
    assert world.client.get("/api/leaderboard").json() == {"items": []}
    listing = world.client.get("/api/matches").json()
    assert listing["live"][0]["id"] == "demo" and listing["recent"] == []
    assert world.client.get("/api/matches/nope/scoreboard").json()["error"] == "match_not_found"


def test_prediction_locking_scoring_and_no_double_points(world):
    world.tick()  # starts the match, no ball yet
    asha, ravi = world.account("asha"), world.account("ravi")
    url = "/api/matches/demo/predictions"
    current = world.client.get(f"{url}/current", headers=asha).json()
    assert current["open"] and current["target_over"] == 0 and current["mine"] is None

    pick = {"target_over": 0, "category": "6-10"}
    assert world.client.post(url, json=pick, headers=asha).status_code == 201
    assert world.client.post(url, json=pick, headers=asha).json()["error"] == "prediction_exists"
    assert world.client.post(url, json=pick | {"target_over": 3}, headers=ravi).json()["error"] == "prediction_closed"
    assert world.client.post(url, json=pick).status_code == 401

    world.tick()  # the first ball of over 1 is bowled
    late = world.client.post(url, json=pick, headers=ravi)
    assert late.status_code == 409 and late.json()["error"] == "prediction_closed"

    for _ in range(40):
        world.tick()
        history = world.client.get("/api/users/me/predictions", headers=asha).json()
        if history["items"][0]["status"] == "resolved":
            break
    item = history["items"][0]
    assert item["status"] == "resolved" and item["points"] in (0, 3, 10)
    assert history["total_points"] == item["points"]

    world.tick(12)  # more overs pass, points must not change
    assert world.client.get("/api/users/me/predictions", headers=asha).json()["total_points"] == item["points"]
    board = world.client.get("/api/leaderboard").json()["items"]
    assert [(r["username"], r["points"], r["predictions"]) for r in board] == [("asha", item["points"], 1)]


def test_websocket_replay_snapshot_and_unknown_match(world):
    world.tick(15)
    with world.session() as db:
        last = db.scalar(select(Match.last_sequence))
    with world.client.websocket_connect("/ws/matches/demo?since=5") as ws:  # a fan who missed events 6 onwards
        missed = [ws.receive_json() for _ in range(last - 5)]
    assert [e["sequence"] for e in missed] == list(range(6, last + 1))
    assert all(e["type"] != "match_snapshot" for e in missed)
    assert {"type", "match_id", "match_instance_id", "sequence", "timestamp", "data"} == set(missed[0])

    for path in ("/ws/matches/demo", "/ws/matches/demo?since=99999"):  # new fan, or too far ahead to replay
        with world.client.websocket_connect(path) as ws:
            snapshot = ws.receive_json()
        assert snapshot["type"] == "match_snapshot" and snapshot["sequence"] == last and "score" in snapshot["data"]

    with world.client.websocket_connect("/ws/matches/nope") as ws:
        assert ws.receive_json()["type"] == "error"



def last_sequence(world):
    with world.session() as db:
        return db.scalar(select(Match.last_sequence))


def test_chat_travels_as_sequenced_events(world, monkeypatch):
    monkeypatch.setattr("app.api.chat.allow", lambda user_id: True)
    monkeypatch.setattr("app.api.chat.publish", lambda events: None)
    world.tick(3)
    fan, boss = world.account("asha"), world.account("boss")
    with world.session() as db:
        db.query(User).filter_by(username="boss").update({"role": "admin"})
        db.commit()

    sent = world.client.post("/api/matches/demo/chat", json={"message": "What a chase this is"}, headers=fan)
    assert sent.status_code == 201
    posted, before = sent.json(), last_sequence(world)
    with world.client.websocket_connect(f"/ws/matches/demo?since={before - 1}") as ws:
        event = ws.receive_json()
    assert (event["type"], event["sequence"], event["data"]) == ("chat_message", before, posted)
    assert posted["user"] == "asha" and posted["message"] == "What a chase this is"

    rude = world.client.post("/api/matches/demo/chat", json={"message": "you idiot"}, headers=fan)
    assert rude.status_code == 422 and last_sequence(world) == before  # a blocked message is never broadcast

    assert world.client.delete(f"/api/admin/chat/{posted['id']}", headers=fan).status_code == 403
    assert world.client.delete(f"/api/admin/chat/{posted['id']}", headers=boss).status_code == 204
    with world.client.websocket_connect(f"/ws/matches/demo?since={before}") as ws:
        removal = ws.receive_json()
    assert (removal["type"], removal["data"]) == ("chat_message_deleted", {"id": posted["id"]})
    assert world.client.get("/api/matches/demo/chat").json()["items"] == []


def test_single_instance_broadcast_reaches_a_connected_fan(world, monkeypatch):
    monkeypatch.setattr(settings, "single_instance", True)
    world.tick(3)
    last = last_sequence(world)
    event = {"type": "chat_message", "match_id": "demo", "match_instance_id": 1, "sequence": last + 1,
             "timestamp": "2026-12-26T10:00:00+00:00", "data": {"id": 1, "user": "asha", "message": "hi", "created_at": "x"}}
    with TestClient(app) as client:  # runs the real start-up code
        with client.websocket_connect("/ws/matches/demo") as ws:
            assert ws.receive_json()["type"] == "match_snapshot"
            redis_service.publish([event])  # what the simulator thread does after saving a ball
            assert ws.receive_json() == event
    assert redis_service.local_broadcast is None  # cleaned up on shutdown


def test_match_detail_and_http_event_replay(world):
    world.tick(10)
    detail = world.client.get("/api/matches/demo").json()
    assert (detail["id"], detail["format"], detail["overs_limit"]) == ("demo", "T20", 20)
    assert len(detail["teams"]) == 2 and detail["current_instance"]["status"] == "live"
    page = world.client.get("/api/matches/demo/events?since=3&limit=4").json()
    assert [e["sequence"] for e in page["items"]] == [4, 5, 6, 7]
    assert {"type", "match_id", "match_instance_id", "sequence", "timestamp", "data"} == set(page["items"][0])
    assert page["last_sequence"] == last_sequence(world)
    assert world.client.get("/api/matches/nope").status_code == 404
    assert world.client.get("/api/matches/nope/events").status_code == 404
