import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-" * 4)

import pytest

from app.api.ai import rule_answer
from app.services.push_tasks import wicket_payload

BOARD = {"batting_team": "Jaipur", "innings": 2, "score": "88/4", "overs": "10.2", "crr": 8.5, "target": 150,
         "runs_required": 62, "balls_remaining": 58, "rrr": 6.41, "partnership": 23}
STATS = {2: {"summary": {"highest_scorer": {"name": "Arjun", "runs": 41},
                         "best_bowler": {"name": "Harsh", "wickets": 3, "runs": 19}}}}


@pytest.mark.parametrize("question,expected", [
    ("How many runs are required?", "62 runs from 58 balls"), ("Who is the top scorer?", "Arjun"),
    ("Who is bowling best?", "Harsh"), ("What is the score?", "88/4"),
    ("What is the current partnership?", "23"), ("Who will win the world cup?", None)])
def test_rule_answers_come_from_match_data(question, expected):
    answer = rule_answer(question, BOARD, STATS)
    assert (answer is None) if expected is None else expected in answer


def test_wicket_payload():
    event = {"data": {"batter": "Arjun", "bowler": "Harsh", "total_runs": 88, "total_wickets": 4, "overs": "10.2"}}
    assert wicket_payload(event)["body"] == "Arjun is out! Harsh strikes. 88/4 after 10.2 overs."
