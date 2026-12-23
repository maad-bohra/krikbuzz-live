import pytest

from app.services.scoring import InningsState, Outcome


def play(*balls, **options):
    state = InningsState(**options)
    for ball in balls:
        state.apply(ball)
    return state


@pytest.mark.parametrize("runs,striker", [(0, 0), (1, 1), (2, 0), (3, 1), (4, 0), (6, 0)])
def test_runs_and_strike(runs, striker):
    state = play(Outcome(runs))
    assert (state.runs, state.striker, state.batters[0]["balls"]) == (runs, striker, 1)


def test_extras_are_not_legal_balls():
    state = play(Outcome(extra_type="wide"), Outcome(4, "noball"))
    assert (state.runs, state.extras, state.legal_balls) == (6, 2, 0)
    assert state.batters[0]["balls"] == 1 and state.bowlers[6]["runs"] == 6


def test_over_completion_swaps_strike_and_bowler():
    state = play(*[Outcome()] * 6)
    assert (state.overs, state.striker, state.bowler) == ("1.0", 1, 7)


def test_wicket_brings_next_batter():
    state = play(Outcome(wicket=True))
    assert (state.wickets, state.striker, state.bowlers[6]["wickets"]) == (1, 2, 1)


@pytest.mark.parametrize("balls,options", [
    ([Outcome(wicket=True)] * 10, {}),
    ([Outcome()] * 6, {"overs_limit": 1}),
    ([Outcome(6)], {"target": 5}),
])
def test_innings_ends(balls, options):
    state = play(*balls, **options)
    assert state.complete
    with pytest.raises(ValueError):
        state.apply(Outcome())
