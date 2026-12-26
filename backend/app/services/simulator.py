import logging
import random
from types import SimpleNamespace
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.match import Delivery, Innings, Match, MatchInstance, Player, Team
from app.services.events import add_event
from app.services.generator import commentary, next_outcome
from app.services.predictions import resolve_over, void_remaining
from app.services.scoring import InningsState, Outcome

log = logging.getLogger(__name__)

SQUADS = {
    ("Jaipur Royals XI", "JAI"): "Arjun,Kabir,Vivaan,Rohan,Ishaan,Dev,Aman,Zaid,Nikhil,Sahil,Yash",
    ("Mumbai Meteors", "MUM"): "Aditya,Reyansh,Farhan,Karan,Neel,Om,Pranav,Imran,Tarun,Varun,Harsh",
}


def ensure_demo(db: Session) -> None:
    if db.scalar(select(Match.id).where(Match.public_id == "demo")):
        return
    ids = []
    for (name, short), players in SQUADS.items():
        team = Team(name=name, abbreviation=short)
        db.add(team)
        db.flush()
        ids.append(team.id)
        for order, player in enumerate(players.split(",")):
            role = "bowler" if order >= 6 else "batter"
            db.add(Player(name=player, team_id=team.id, player_role=role, batting_order=order))
    db.add(Match(public_id="demo", team_a_id=ids[0], team_b_id=ids[1]))
    db.commit()


_squads: dict[int, list] = {}


def squad(db: Session, team_id: int) -> list:
    """Squads never change, so each one is read from the database once per process."""
    if team_id not in _squads:
        rows = db.scalars(select(Player).where(Player.team_id == team_id).order_by(Player.batting_order))
        _squads[team_id] = [SimpleNamespace(id=p.id, name=p.name) for p in rows]
    return _squads[team_id]


def load_state(db: Session, match: Match, instance: MatchInstance, innings: Innings) -> InningsState:
    """Rebuild from stored balls, so a restart carries on where it stopped."""
    state = InningsState(overs_limit=match.overs_limit,
                         target=instance.target if innings.innings_number == 2 else None)
    balls = db.scalars(select(Delivery).where(Delivery.innings_id == innings.id)
                       .order_by(Delivery.sequence_number))
    for ball in balls:
        state.apply(Outcome(ball.batter_runs, ball.extra_type, ball.wicket))
    return state


def current_innings(db: Session, instance: MatchInstance) -> Innings | None:
    return db.scalar(select(Innings).where(
        Innings.match_instance_id == instance.id,
        Innings.innings_number == instance.current_innings))


def add_innings(db: Session, instance: MatchInstance, number: int) -> None:
    db.add(Innings(match_instance_id=instance.id, innings_number=number,
                   batting_team_id=instance.batting_team_id,
                   bowling_team_id=instance.bowling_team_id))


def runs_in_over(db: Session, innings_id: int, over: int) -> int:
    return db.scalar(select(func.coalesce(func.sum(Delivery.batter_runs + Delivery.extra_runs), 0))
                     .where(Delivery.innings_id == innings_id, Delivery.over_number == over))


def tick(db: Session, public_id: str = "demo") -> list[dict]:
    """Advance the demo match one step. Returns the saved events, to publish after commit."""
    events: list[dict] = []
    match = db.scalar(select(Match).where(Match.public_id == public_id).with_for_update())
    if match is None or match.status != "live":
        db.rollback()
        return events
    instance = db.get(MatchInstance, match.current_instance_id) if match.current_instance_id else None

    if instance is None or instance.status == "completed":
        first, second = random.sample([match.team_a_id, match.team_b_id], 2)
        instance = MatchInstance(match_id=match.id, batting_team_id=first, bowling_team_id=second)
        db.add(instance)
        db.flush()
        add_innings(db, instance, 1)
        match.current_instance_id = instance.id
        add_event(db, match, instance.id, "match_started",
                  {"innings": 1, "batting_team": db.get(Team, first).name}, events)
    elif instance.status == "innings_break":
        instance.batting_team_id, instance.bowling_team_id = (
            instance.bowling_team_id, instance.batting_team_id)
        instance.current_innings, instance.status = 2, "live"
        add_innings(db, instance, 2)
        add_event(db, match, instance.id, "match_started",
                  {"innings": 2, "batting_team": db.get(Team, instance.batting_team_id).name,
                   "target": instance.target}, events)
    else:
        bowl(db, match, instance, events)
    db.commit()
    return events


def bowl(db: Session, match: Match, instance: MatchInstance, events: list) -> None:
    innings = current_innings(db, instance)
    state = load_state(db, match, instance, innings)
    batting, bowling = squad(db, innings.batting_team_id), squad(db, innings.bowling_team_id)
    striker, partner = batting[state.striker], batting[state.non_striker]
    bowler = bowling[state.bowler]
    over, number = state.legal_balls // 6, state.legal_balls % 6 + 1
    ball = next_outcome()
    state.apply(ball)
    text = commentary(ball, striker.name, bowler.name)
    innings.total_runs, innings.wickets = state.runs, state.wickets
    innings.legal_balls, innings.extras = state.legal_balls, state.extras

    def card(position: int) -> dict:  # a batter's score after this ball, for the scoreboard
        stats = state.batters.get(position, {"runs": 0, "balls": 0})
        return {"name": batting[position].name, "runs": stats["runs"], "balls": stats["balls"]}

    sent = add_event(db, match, instance.id, "ball_update", {
        "innings": innings.innings_number, "over": over, "ball": number,
        "runs": ball.batter_runs + ball.extra_runs, "wicket": ball.wicket, "extra": ball.extra_type,
        "total_runs": state.runs, "total_wickets": state.wickets, "overs": state.overs,
        "batter": striker.name, "bowler": bowler.name, "commentary": text,
        "striker": card(state.striker), "non_striker": card(state.non_striker)}, events)
    db.add(Delivery(
        match_instance_id=instance.id, innings_id=innings.id, sequence_number=sent["sequence"],
        over_number=over, delivery_number=number, striker_id=striker.id,
        non_striker_id=partner.id, bowler_id=bowler.id, batter_runs=ball.batter_runs,
        extra_runs=ball.extra_runs, extra_type=ball.extra_type, wicket=ball.wicket,
        dismissed_player_id=striker.id if ball.wicket else None, commentary=text))
    log.info("%s %s", state.overs, text)

    if not ball.extra_type and state.legal_balls % 6 == 0:
        over_runs = runs_in_over(db, innings.id, over)
        add_event(db, match, instance.id, "over_completed",
                  {"innings": innings.innings_number, "over": over + 1, "runs": over_runs,
                   "total_runs": state.runs, "total_wickets": state.wickets}, events)
        resolve_over(db, match, instance.id, innings.id, over, over_runs, events)
    if not state.complete:
        return

    innings.status = "completed"
    if ball.extra_type or state.legal_balls % 6:  # innings ended in the middle of an over
        resolve_over(db, match, instance.id, innings.id, over, runs_in_over(db, innings.id, over), events)
    void_remaining(db, innings.id)
    done = {"innings": innings.innings_number, "runs": state.runs,
            "wickets": state.wickets, "overs": state.overs}
    if instance.current_innings == 1:
        instance.target, instance.status = state.runs + 1, "innings_break"
        add_event(db, match, instance.id, "innings_completed", done | {"target": instance.target}, events)
        return
    instance.status, instance.completed_at = "completed", datetime.now(timezone.utc)
    add_event(db, match, instance.id, "innings_completed", done, events)
    if state.runs >= instance.target:
        winner, margin = innings.batting_team_id, f"{10 - state.wickets} wickets"
    elif state.runs < instance.target - 1:
        winner, margin = innings.bowling_team_id, f"{instance.target - 1 - state.runs} runs"
    else:
        winner = None
    instance.winner_team_id = winner
    instance.result = "Match tied" if winner is None else f"{db.get(Team, winner).name} won by {margin}"
    add_event(db, match, instance.id, "match_completed", {"result": instance.result}, events)
    log.info(instance.result)
