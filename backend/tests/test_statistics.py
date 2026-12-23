
from app.services.statistics import compute


def ball(over, number, runs=0, extra=None, wicket=False, bowler="B1", striker="A", partner="C"):
    return {
        "innings": 1,
        "over": over,
        "ball": number,
        "striker": striker,
        "non_striker": partner,
        "bowler": bowler,
        "batter_runs": runs,
        "extra_runs": 1 if extra else 0,
        "extra_type": extra,
        "wicket": wicket,
    }


def test_batting_bowling_and_extras():
    balls = [
        ball(0, 1, 4),
        ball(0, 2, 6),
        ball(0, 3, extra="wide"),
        ball(0, 3, wicket=True),
        ball(0, 4),
        ball(0, 5),
        ball(0, 6),
    ]

    stats = compute(balls)[1]

    bat = next(b for b in stats["batting"] if b["name"] == "A")

    assert (
        bat["runs"],
        bat["balls"],
        bat["fours"],
        bat["sixes"],
        bat["status"],
    ) == (10, 6, 1, 1, "out")

    assert bat["strike_rate"] == 166.7

    bowl = stats["bowling"][0]

    assert (
        bowl["overs"],
        bowl["runs"],
        bowl["wickets"],
        bowl["economy"],
        bowl["dots"],
    ) == ("1.0", 11, 1, 11.0, 4)

    assert stats["extras"] == {
        "wides": 1,
        "noballs": 0,
        "total": 1,
    }

    assert stats["fall_of_wickets"] == [
        {
            "wicket": 1,
            "score": 11,
            "player": "A",
            "over": "0.3",
        }
    ]


def test_maiden_over_and_powerplay():
    stats = compute(
        [ball(0, n) for n in range(1, 7)] + [ball(1, 1, 6)]
    )[1]

    assert stats["bowling"][0]["maidens"] == 1

    assert stats["summary"]["powerplay"] == {
        "runs": 6,
        "wickets": 0,
    }

    assert [
        o["cumulative"] for o in stats["runs_per_over"]
    ] == [0, 6]
