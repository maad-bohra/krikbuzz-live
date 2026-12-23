from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.match import Delivery, Match, MatchInstance, Team
from app.services.simulator import current_innings, load_state, squad

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("/{match_id}/scoreboard")
def scoreboard(match_id: str, db: Session = Depends(get_db)):
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    if match is None or match.current_instance_id is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found or not started."})
    instance = db.get(MatchInstance, match.current_instance_id)
    innings = current_innings(db, instance)
    state = load_state(db, match, instance, innings)
    batting, bowling = squad(db, innings.batting_team_id), squad(db, innings.bowling_team_id)
    recent = db.scalars(select(Delivery).where(Delivery.innings_id == innings.id)
                        .order_by(Delivery.sequence_number.desc()).limit(6)).all()
    remaining = match.overs_limit * 6 - state.legal_balls
    needed = max(state.target - state.runs, 0) if state.target else None

    def batter(position: int) -> dict:
        stats = state.batters.get(position, {"runs": 0, "balls": 0})
        return {"name": batting[position].name, "runs": stats["runs"], "balls": stats["balls"]}

    return {
        "match_instance_id": instance.id,
        "status": instance.status,
        "innings": innings.innings_number,
        "batting_team": db.get(Team, innings.batting_team_id).name,
        "score": f"{state.runs}/{state.wickets}",
        "overs": state.overs,
        "crr": round(state.runs * 6 / state.legal_balls, 2) if state.legal_balls else 0,
        "target": state.target,
        "runs_required": needed,
        "balls_remaining": remaining,
        "rrr": round(needed * 6 / remaining, 2) if needed is not None and remaining else None,
        "striker": batter(state.striker),
        "non_striker": batter(state.non_striker),
        "bowler": bowling[state.bowler].name,
        "partnership": state.partnership,
        "last_six": [ball.commentary for ball in recent],
        "result": instance.result,
    }
