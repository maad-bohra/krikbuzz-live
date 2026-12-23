from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import current_user
from app.db.database import get_db
from app.models.match import Delivery, Match, MatchInstance
from app.models.prediction import Prediction
from app.models.user import User
from app.services.predictions import CATEGORIES
from app.services.simulator import current_innings

router = APIRouter(tags=["predictions"])


class PredictionIn(BaseModel):
    target_over: int = Field(ge=0, le=99)
    category: Literal["0-5", "6-10", "11+"]


def conflict(code: str, message: str) -> HTTPException:
    return HTTPException(409, {"error": code, "message": message})


def open_over(db: Session, match: Match):
    """The next over that has not started, or None if predictions are closed."""
    instance = db.get(MatchInstance, match.current_instance_id) if match.current_instance_id else None
    innings = current_innings(db, instance) if instance and instance.status == "live" else None
    if innings is None or innings.status != "live":
        return None, None
    last = db.scalar(select(func.max(Delivery.over_number)).where(Delivery.innings_id == innings.id))
    target = 0 if last is None else last + 1
    return (innings, target) if target < match.overs_limit else (None, None)


@router.post("/api/matches/{match_id}/predictions", status_code=201)
def submit(match_id: str, body: PredictionIn, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    # Locking the match row stops the simulator bowling while we check the deadline.
    match = db.scalar(select(Match).where(Match.public_id == match_id).with_for_update())
    if match is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found."})
    innings, target = open_over(db, match)
    if innings is None or body.target_over != target:
        raise conflict("prediction_closed", "Predictions for this over are closed.")
    db.add(Prediction(user_id=user.id, match_instance_id=match.current_instance_id,
                      innings_id=innings.id, target_over=target, predicted_category=body.category))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("prediction_exists", "You already predicted this over.")
    return {"target_over": target, "category": body.category, "status": "pending"}


@router.get("/api/matches/{match_id}/predictions/current")
def current(match_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.scalar(select(Match).where(Match.public_id == match_id))
    if match is None:
        raise HTTPException(404, {"error": "match_not_found", "message": "Match not found."})
    innings, target = open_over(db, match)
    mine = innings and db.scalar(select(Prediction.predicted_category).where(
        Prediction.user_id == user.id, Prediction.innings_id == innings.id,
        Prediction.target_over == target))
    return {"open": innings is not None, "target_over": target, "innings": innings and innings.innings_number,
            "categories": list(CATEGORIES), "mine": mine or None}


@router.get("/api/users/me/predictions")
def history(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Prediction).where(Prediction.user_id == user.id)
                      .order_by(Prediction.id.desc()).limit(limit).offset(offset)).all()
    return {"total_points": user.total_points,
            "items": [{"over": p.target_over + 1, "predicted": p.predicted_category,
                       "actual": p.actual_category, "points": p.points_awarded,
                       "status": p.status, "created_at": p.created_at} for p in rows]}
