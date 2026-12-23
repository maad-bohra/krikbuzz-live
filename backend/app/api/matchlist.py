from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.matches import scoreboard
from app.db.database import get_db
from app.models.match import Match, MatchInstance, Team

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
