"""Prediction scoring and the leaderboard. All points are decided here, never in the browser."""
from datetime import datetime, timezone

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.prediction import Prediction
from app.models.user import User
from app.services.events import add_event

CATEGORIES = ("0-5", "6-10", "11+")


def category_for(runs: int) -> str:
    return CATEGORIES[0] if runs <= 5 else CATEGORIES[1] if runs <= 10 else CATEGORIES[2]


def points_for(predicted: str, actual: str) -> int:
    gap = abs(CATEGORIES.index(predicted) - CATEGORIES.index(actual))
    return {0: 10, 1: 3}.get(gap, 0)


def resolve_over(db: Session, match, instance_id: int, innings_id: int, over: int,
                 runs: int, events: list) -> None:
    """Settle every pending prediction for one over. Only pending ones are touched, so points go out once."""
    actual = category_for(runs)
    rows = db.execute(select(Prediction, User).join(User, User.id == Prediction.user_id).where(
        Prediction.innings_id == innings_id, Prediction.target_over == over,
        Prediction.status == "pending").with_for_update(of=Prediction)).all()
    if not rows:
        return
    now = datetime.now(timezone.utc)
    for prediction, user in rows:
        points = points_for(prediction.predicted_category, actual)
        prediction.status, prediction.actual_category = "resolved", actual
        prediction.points_awarded, prediction.resolved_at = points, now
        user.total_points = User.total_points + points
        add_event(db, match, instance_id, "prediction_result",
                  {"user_id": user.id, "username": user.username, "over": over + 1,
                   "predicted": prediction.predicted_category, "actual": actual,
                   "runs": runs, "points": points}, events)
    db.flush()
    add_event(db, match, instance_id, "leaderboard_update", {"top": leaderboard(db, 10, 0)}, events)


def void_remaining(db: Session, innings_id: int) -> None:
    """The innings ended, so predictions for overs that will never be bowled earn nothing."""
    for prediction in db.scalars(select(Prediction).where(
            Prediction.innings_id == innings_id, Prediction.status == "pending")):
        prediction.status = "void"


def leaderboard(db: Session, limit: int, offset: int) -> list[dict]:
    exact = func.sum(case((Prediction.points_awarded == 10, 1), else_=0))
    near = func.sum(case((Prediction.points_awarded == 3, 1), else_=0))
    rows = db.execute(
        select(User.id, User.username, User.total_points, func.count(Prediction.id), exact, near)
        .join(Prediction, Prediction.user_id == User.id).where(Prediction.status == "resolved")
        .group_by(User.id)
        .order_by(User.total_points.desc(), exact.desc(), User.id)  # ties: more exact picks, then earlier signup
        .limit(limit).offset(offset)).all()
    streaks = {row[0]: [0, False] for row in rows}  # user id -> [streak, finished]
    recent = db.execute(select(Prediction.user_id, Prediction.points_awarded).where(
        Prediction.user_id.in_(list(streaks)), Prediction.status == "resolved")
        .order_by(Prediction.resolved_at.desc(), Prediction.id.desc())).all()
    for user_id, points in recent:
        count, finished = streaks[user_id]
        if not finished and points == 10:
            streaks[user_id][0] += 1
        else:
            streaks[user_id][1] = True
    return [{"rank": offset + i + 1, "username": name, "points": points, "predictions": total,
             "correct": correct, "adjacent": adjacent, "accuracy": round(correct * 100 / total, 1),
             "streak": streaks[uid][0]}
            for i, (uid, name, points, total, correct, adjacent) in enumerate(rows)]
