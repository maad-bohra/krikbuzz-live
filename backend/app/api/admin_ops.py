import secrets
from datetime import datetime, timezone
from typing import Literal

import redis
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import require_admin
from app.db.database import get_db
from app.models.chat import ChatMessage, ModerationLog
from app.models.match import Innings, Match, MatchInstance, Player, Team
from app.models.prediction import Prediction
from app.models.user import User
from app.services import redis_service
from app.services.events import add_event
from app.services.predictions import void_remaining
from app.services.redis_service import publish
from app.websockets.manager import manager

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

TRANSITIONS = {"start": ({"scheduled", "stopped"}, "live"), "pause": ({"live"}, "paused"),
               "resume": ({"paused"}, "live"), "stop": ({"live", "paused", "scheduled"}, "stopped")}


def fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"error": code, "message": message})


class NewMatch(BaseModel):
    team_a_name: str = Field(min_length=2, max_length=60)
    team_a_abbr: str = Field(min_length=2, max_length=5)
    team_b_name: str = Field(min_length=2, max_length=60)
    team_b_abbr: str = Field(min_length=2, max_length=5)
    overs_limit: int = Field(default=20, ge=1, le=20)


def make_team(db: Session, name: str, abbr: str) -> int:
    team = Team(name=name.strip(), abbreviation=abbr.strip().upper())
    db.add(team)
    db.flush()
    for order in range(11):
        db.add(Player(name=f"{team.abbreviation} Player {order + 1}", team_id=team.id,
                      player_role="bowler" if order >= 6 else "batter", batting_order=order))
    return team.id


@router.post("/matches", status_code=201)
def create_match(body: NewMatch, db: Session = Depends(get_db)):
    public_id = f"m-{secrets.token_hex(3)}"
    try:
        first = make_team(db, body.team_a_name, body.team_a_abbr)
        second = make_team(db, body.team_b_name, body.team_b_abbr)
        db.add(Match(public_id=public_id, team_a_id=first, team_b_id=second,
                     overs_limit=body.overs_limit, status="scheduled"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise fail(409, "team_exists", "A team with that name already exists.")
    return {"match_id": public_id}


@router.get("/matches")
def list_matches(db: Session = Depends(get_db)):
    rows = db.execute(select(Match, MatchInstance.status).outerjoin(
        MatchInstance, MatchInstance.id == Match.current_instance_id).order_by(Match.id)).all()
    return [{"id": m.public_id, "status": m.status, "instance_status": status,
             "last_sequence": m.last_sequence} for m, status in rows]


def abandon(db: Session, match: Match) -> None:
    instance = db.get(MatchInstance, match.current_instance_id) if match.current_instance_id else None
    if instance is None or instance.status == "completed":
        return
    for innings in db.scalars(select(Innings).where(Innings.match_instance_id == instance.id)):
        innings.status = "completed"
        void_remaining(db, innings.id)
    instance.status, instance.result = "completed", "Abandoned by admin"
    instance.completed_at = datetime.now(timezone.utc)


@router.post("/matches/{match_id}/{action}")
def control(match_id: str, action: Literal["start", "pause", "resume", "stop", "reset"],
            db: Session = Depends(get_db)):
    match = db.scalar(select(Match).where(Match.public_id == match_id).with_for_update())
    if match is None:
        raise fail(404, "match_not_found", "Match not found.")
    events: list[dict] = []
    if action == "reset":  # the simulator starts a fresh instance on its next step
        abandon(db, match)
        match.status = "live"
    else:
        allowed, new_status = TRANSITIONS[action]
        if match.status not in allowed:
            raise fail(409, "invalid_transition", f"Cannot {action} a match that is {match.status}.")
        match.status = new_status
        if match.current_instance_id and action in ("pause", "resume"):
            add_event(db, match, match.current_instance_id, "match_paused", {"paused": action == "pause"}, events)
    db.commit()
    publish(events)
    return {"match_id": match_id, "status": match.status}


@router.get("/users/activity")
def user_activity(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                  db: Session = Depends(get_db)):
    predictions = select(func.count(Prediction.id)).where(Prediction.user_id == User.id).scalar_subquery()
    messages = select(func.count(ChatMessage.id)).where(ChatMessage.user_id == User.id).scalar_subquery()
    rows = db.execute(select(User, predictions, messages).order_by(User.id).limit(limit).offset(offset)).all()
    return [{"id": u.id, "username": u.username, "email": u.email, "role": u.role,
             "total_points": u.total_points, "predictions": p, "messages": m} for u, p, m in rows]


class RoleIn(BaseModel):
    role: Literal["fan", "admin"]


@router.patch("/users/{user_id}")
def set_role(user_id: int, body: RoleIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise fail(404, "user_not_found", "User not found.")
    if user.id == admin.id:
        raise fail(409, "self_change", "You cannot change your own role.")
    user.role = body.role
    user.token_version += 1  # forces a fresh login with the new role
    db.commit()
    return {"id": user.id, "role": user.role}


@router.post("/users/{user_id}/revoke", status_code=204)
def revoke(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise fail(404, "user_not_found", "User not found.")
    user.token_version += 1
    db.commit()


@router.get("/chat/recent")
def recent_chat(limit: int = Query(50, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.execute(select(ChatMessage, User.username).join(User, User.id == ChatMessage.user_id)
                      .order_by(ChatMessage.id.desc()).limit(limit)).all()
    return [{"id": m.id, "user": name, "message": m.message, "created_at": m.created_at,
             "is_deleted": m.is_deleted} for m, name in rows]


@router.get("/moderation")
def moderation(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.execute(select(ModerationLog, User.username).join(User, User.id == ModerationLog.user_id)
                      .order_by(ModerationLog.id.desc()).limit(limit)).all()
    return {"rejected_total": db.scalar(select(func.count(ModerationLog.id))),
            "items": [{"id": m.id, "user": name, "message": m.message, "reason": m.reason,
                       "created_at": m.created_at} for m, name in rows]}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    cache, health = redis_service.client, {}
    try:
        db.execute(text("SELECT 1"))
        health["database"] = "ok"
    except Exception:
        health["database"] = "down"
    try:
        cache.ping()
        health["redis"] = "ok"
    except redis.RedisError:
        health["redis"] = "down"

    def read(operation):
        try:
            return operation()
        except redis.RedisError:
            return None

    live = db.scalars(select(Match.public_id).where(Match.status == "live")).all()
    simulator = {m: {1: "running", 0: "not running", None: "unknown"}[read(lambda: cache.exists(f"lock:sim:{m}"))]
                 for m in live}
    stamp = lambda key: int(value) if (value := read(lambda: cache.get(key))) else None  # noqa: E731
    count = lambda model: db.scalar(select(func.count(model.id)))  # noqa: E731
    return {"websocket_connections": manager.connection_count, "active_matches": len(live),
            "simulator": simulator, "users": count(User), "predictions": count(Prediction),
            "chat_messages": count(ChatMessage), "health": health,
            "ai": {"configured": bool(settings.groq_api_key), "last_ok": stamp("ai:last_ok"),
                   "last_error": stamp("ai:last_error")}}
