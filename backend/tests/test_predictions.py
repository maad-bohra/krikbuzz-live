from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import event, match, prediction, user  # noqa: F401
from app.models.prediction import Prediction
from app.models.user import User
from app.services.predictions import CATEGORIES, category_for, leaderboard, points_for, resolve_over


@pytest.mark.parametrize("runs,expected", [(0, "0-5"), (5, "0-5"), (6, "6-10"), (10, "6-10"), (11, "11+")])
def test_categories(runs, expected):
    assert category_for(runs) == expected


def test_points_table():
    table = [[10, 3, 0], [3, 10, 3], [0, 3, 10]]
    for i, predicted in enumerate(CATEGORIES):
        for j, actual in enumerate(CATEGORIES):
            assert points_for(predicted, actual) == table[i][j]


def test_points_are_awarded_once_and_ranked():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([User(id=1, username="asha", email="a@x.io", password_hash="x"),
                    User(id=2, username="ravi", email="r@x.io", password_hash="x")])
        db.add_all([Prediction(user_id=1, match_instance_id=1, innings_id=1, target_over=0, predicted_category="6-10"),
                    Prediction(user_id=2, match_instance_id=1, innings_id=1, target_over=0, predicted_category="0-5")])
        db.commit()
        fake_match, events = SimpleNamespace(id=1, public_id="demo", last_sequence=0), []
        resolve_over(db, fake_match, 1, 1, 0, 8, events)
        resolve_over(db, fake_match, 1, 1, 0, 8, events)  # second run must change nothing
        db.commit()
        assert [db.get(User, i).total_points for i in (1, 2)] == [10, 3]
        assert [e["type"] for e in events].count("prediction_result") == 2
        board = leaderboard(db, 10, 0)
        assert [(r["rank"], r["username"], r["streak"]) for r in board] == [(1, "asha", 1), (2, "ravi", 0)]
