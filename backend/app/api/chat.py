from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import current_user, require_admin
from app.db.database import get_db
from app.models.chat import ChatMessage, ModerationLog
from app.models.match import Match
from app.models.user import User
from app.services.ai_service import moderate as ai_moderate
from app.services.events import add_event
from app.services.moderation import check, clean
from app.services.redis_service import allow, publish

router = APIRouter(tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(max_length=500)


def fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"error": code, "message": message})


def locked_match(db: Session, **where) -> Match:
    """Lock the match row so chat events get their sequence number in order, beside the simulator's."""
    match = db.scalar(select(Match).filter_by(**where).with_for_update())
    if match is None:
        raise fail(404, "match_not_found", "Match not found.")
    if match.current_instance_id is None:
        raise fail(409, "match_not_started", "The match has not started yet.")
    return match


@router.post("/api/matches/{match_id}/chat", status_code=201)
def send(match_id: str, body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    text = clean(body.message)
    if not text:
        raise fail(422, "empty_message", "Message cannot be empty.")
    if not allow(user.id):
        raise fail(429, "rate_limited", "You are sending messages too fast. Please slow down.")
    approved, reason = check(text)
    if approved:
        approved, reason = ai_moderate(text)  # second opinion; skipped if AI is down
    if not approved:
        db.add(ModerationLog(user_id=user.id, message=text, moderation_result="rejected", reason=reason))
        db.commit()
        raise fail(422, "moderation_rejected", "Your message violates the chat guidelines.")

    match = locked_match(db, public_id=match_id)
    stamp = datetime.now(timezone.utc)
    row = ChatMessage(user_id=user.id, match_id=match.id, message=text, created_at=stamp)
    db.add(row)
    db.flush()
    data = {"id": row.id, "user": user.username, "message": text, "created_at": stamp.isoformat()}
    events: list[dict] = []
    add_event(db, match, match.current_instance_id, "chat_message", data, events)
    db.commit()
    publish(events)
    return data


@router.get("/api/matches/{match_id}/chat")
def history(match_id: str, before: int | None = None, limit: int = Query(30, ge=1, le=100),
            db: Session = Depends(get_db)):
    """Newest first. Pass the last id you have as `before` to load older messages."""
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    if match is None:
        raise fail(404, "match_not_found", "Match not found.")
    query = select(ChatMessage, User.username).join(User, User.id == ChatMessage.user_id).where(
        ChatMessage.match_id == match.id, ChatMessage.is_deleted.is_(False))
    if before:
        query = query.where(ChatMessage.id < before)
    rows = db.execute(query.order_by(ChatMessage.id.desc()).limit(limit)).all()
    return {"items": [{"id": m.id, "user": name, "message": m.message,
                       "created_at": m.created_at.isoformat()} for m, name in rows],
            "next_before": rows[-1][0].id if len(rows) == limit else None}


@router.delete("/api/admin/chat/{message_id}", status_code=204, dependencies=[Depends(require_admin)])
def remove(message_id: int, db: Session = Depends(get_db)):
    row = db.get(ChatMessage, message_id)
    if row is None or row.is_deleted:
        raise fail(404, "message_not_found", "Message not found.")
    match = locked_match(db, id=row.match_id)
    row.is_deleted = True
    events: list[dict] = []
    add_event(db, match, match.current_instance_id, "chat_message_deleted", {"id": row.id}, events)
    db.commit()
    publish(events)
