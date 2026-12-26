from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.matches import scoreboard
from app.db.database import get_db
from app.models.event import MatchEvent
from app.models.match import Match, MatchInstance, Team
from app.services.events import envelope

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("")
def list_matches(db: Session = Depends(get_db)):
    matches = db.scalars(select(Match).order_by(Match.id)).all()
    recent = db.scalars(select(MatchInstance).where(MatchInstance.status == "completed")
                        .order_by(MatchInstance.id.desc()).limit(5)).all()
    return {
        "live": [{"id": m.public_id, "format": m.format, "status": m.status,
                  "scoreboard": scoreboard(m.public_id, db) if m.current_instance_id else None}
                 for m in matches],
        "recent": [{"id": i.id, "result": i.result, "completed_at": i.completed_at} for i in recent],
    }


def find(db: Session, match_id: str) -> Match:
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    if match is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found."})
    return match


@router.get("/{match_id}")
def match_detail(match_id: str, db: Session = Depends(get_db)):
    match = find(db, match_id)
    teams = [db.get(Team, match.team_a_id), db.get(Team, match.team_b_id)]
    instance = db.get(MatchInstance, match.current_instance_id) if match.current_instance_id else None
    return {"id": match.public_id, "format": match.format, "overs_limit": match.overs_limit,
            "status": match.status, "last_sequence": match.last_sequence,
            "teams": [{"name": t.name, "abbreviation": t.abbreviation} for t in teams],
            "current_instance": instance and {"id": instance.id, "status": instance.status,
                                              "innings": instance.current_innings, "target": instance.target,
                                              "result": instance.result}}


@router.get("/{match_id}/events")
def match_events(match_id: str, since: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                 db: Session = Depends(get_db)):
    """The same events the WebSocket replays, over plain HTTP, oldest first."""
    match = find(db, match_id)
    rows = db.scalars(select(MatchEvent).where(MatchEvent.match_id == match.id, MatchEvent.sequence_number > since)
                      .order_by(MatchEvent.sequence_number).limit(limit)).all()
    return {"items": [envelope(match_id, r.match_instance_id, r.sequence_number, r.event_type, r.payload, r.created_at)
                      for r in rows], "last_sequence": match.last_sequence}
