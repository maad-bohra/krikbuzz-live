from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.event import MatchEvent
from app.models.match import Delivery, Innings, Match, Player
from app.services.statistics import compute

router = APIRouter(prefix="/api/matches", tags=["statistics"])


def stats_for(match_id: str, db: Session, instance: int | None) -> tuple[int, dict]:
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    instance = instance or (match.current_instance_id if match else None)
    if instance is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found or not started."})
    names = {p.id: p.name for p in db.scalars(select(Player))}
    numbers = {i.id: i.innings_number for i in db.scalars(
        select(Innings).where(Innings.match_instance_id == instance))}
    rows = db.scalars(select(Delivery).where(Delivery.match_instance_id == instance)
                      .order_by(Delivery.sequence_number))
    return instance, compute([{
        "innings": numbers[d.innings_id], "over": d.over_number, "ball": d.delivery_number,
        "striker": names[d.striker_id], "non_striker": names[d.non_striker_id],
        "bowler": names[d.bowler_id], "batter_runs": d.batter_runs, "extra_runs": d.extra_runs,
        "extra_type": d.extra_type, "wicket": d.wicket} for d in rows])


def pick(match_id: str, db: Session, instance: int | None, keys: tuple) -> dict:
    instance, stats = stats_for(match_id, db, instance)
    return {"match_instance_id": instance,
            "innings": [{"innings": n} | {k: s[k] for k in keys} for n, s in stats.items()]}


@router.get("/{match_id}/scorecard")
def scorecard(match_id: str, instance: int | None = None, db: Session = Depends(get_db)):
    return pick(match_id, db, instance, ("total", "batting", "bowling", "extras", "fall_of_wickets"))


@router.get("/{match_id}/statistics")
def statistics(match_id: str, instance: int | None = None, db: Session = Depends(get_db)):
    return pick(match_id, db, instance, ("total", "runs_per_over", "summary"))


@router.get("/{match_id}/deliveries")
def deliveries(match_id: str, before: int | None = None, limit: int = Query(30, ge=1, le=100),
               db: Session = Depends(get_db)):
    """Commentary, newest first. Pass the last sequence you have as `before` to load older balls."""
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    if match is None or match.current_instance_id is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found or not started."})
    query = select(Delivery).where(Delivery.match_instance_id == match.current_instance_id)
    if before:
        query = query.where(Delivery.sequence_number < before)
    rows = db.scalars(query.order_by(Delivery.sequence_number.desc()).limit(limit)).all()
    ai: dict = {}
    if rows:  # AI comments are saved as events that point back at their ball
        found = db.scalars(select(MatchEvent).where(
            MatchEvent.match_id == match.id, MatchEvent.event_type == "ai_commentary",
            MatchEvent.sequence_number > min(d.sequence_number for d in rows)))
        ai = {e.payload["for_sequence"]: e.payload["text"] for e in found}
    return {"items": [{"sequence": d.sequence_number, "over": d.over_number, "ball": d.delivery_number,
                       "runs": d.batter_runs + d.extra_runs, "wicket": d.wicket,
                       "extra": d.extra_type, "commentary": d.commentary,
                       "ai": ai.get(d.sequence_number)} for d in rows],
            "next_before": rows[-1].sequence_number if len(rows) == limit else None}
