"""Background AI jobs. They run in a small thread pool, so the simulator never waits for them."""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.ai import AISummary
from app.models.match import Innings, Match, Team
from app.services import ai_service
from app.services.events import add_event
from app.services.redis_service import client, publish

log = logging.getLogger(__name__)
pool = ThreadPoolExecutor(max_workers=2)
slots = threading.BoundedSemaphore(4)  # extra jobs are skipped, never queued up

COMMENTARY_SYSTEM = (
    "You are a cricket commentator. Write one or two short, lively sentences about the ball described. "
    "Use ONLY the facts given. Never invent players, runs, wickets or events.")
SUMMARY_SYSTEM = (
    "You write short cricket match reports of at most 90 words. Use ONLY the facts given. "
    "Never invent players, scores or events.")


def schedule(events: list[dict]) -> None:
    """Called after events are published. Only big moments get AI: wickets, boundaries, innings ends."""
    for event in events:
        data = event["data"]
        if event["type"] == "ball_update" and (
                settings.ai_commentary_mode == "all" or data["wicket"] or data["runs"] >= 4):
            job = commentary_job
        elif event["type"] in ("innings_completed", "match_completed"):
            job = summary_job
        else:
            continue
        if slots.acquire(blocking=False):
            pool.submit(run, job, event)


def run(job, event: dict) -> None:
    try:
        job(event)
    except Exception:
        log.exception("AI job failed")
    finally:
        slots.release()


def emit(public_id: str, instance_id: int, event_type: str, data: dict) -> None:
    with SessionLocal() as db:
        match = db.scalar(select(Match).where(Match.public_id == public_id).with_for_update())
        out: list[dict] = []
        add_event(db, match, instance_id, event_type, data, out)
        db.commit()
    publish(out)


def commentary_job(event: dict) -> None:
    d = event["data"]
    if not client.set(f"ai:comm:{event['match_id']}:{event['sequence']}", 1, nx=True, ex=3600):
        return  # already generated for this ball
    facts = (f"Ball {d['over']}.{d['ball']}. Bowler: {d['bowler']}. Batter: {d['batter']}. "
             f"Runs on the ball: {d['runs']}. Extra: {d['extra'] or 'none'}. Wicket: {'yes' if d['wicket'] else 'no'}. "
             f"Score after the ball: {d['total_runs']}/{d['total_wickets']} after {d['overs']} overs.")
    text = ai_service.complete(COMMENTARY_SYSTEM, facts, max_tokens=80, timeout=6)
    if text and ai_service.grounded(text, facts):
        emit(event["match_id"], event["match_instance_id"], "ai_commentary",
             {"for_sequence": event["sequence"], "text": text[:300]})


def describe(team: str, stats: dict) -> str:
    total, summary = stats["total"], stats["summary"]
    parts = [f"{team} scored {total['runs']}/{total['wickets']} in {total['overs']} overs."]
    if summary["highest_scorer"]:
        parts.append(f"Top scorer: {summary['highest_scorer']['name']} with {summary['highest_scorer']['runs']}.")
    if summary["best_bowler"]:
        best = summary["best_bowler"]
        parts.append(f"Best bowler: {best['name']} took {best['wickets']} wickets for {best['runs']} runs.")
    parts.append(f"Powerplay: {summary['powerplay']['runs']}/{summary['powerplay']['wickets']}. "
                 f"Boundary balls: {summary['boundary_pct']}%.")
    return " ".join(parts)


def facts_text(teams: dict, stats: dict, result: str | None) -> str:
    lines = [describe(teams[number], s) for number, s in stats.items()]
    return "\n".join(lines + ([f"Result: {result}."] if result else []))


def summary_job(event: dict) -> None:
    from app.api.stats import stats_for  # imported here to keep worker start-up light
    instance_id, number = event["match_instance_id"], event["data"].get("innings")
    kind = "innings" if number else "match"
    with SessionLocal() as db:
        innings = list(db.scalars(select(Innings).where(Innings.match_instance_id == instance_id)))
        innings_id = next((i.id for i in innings if i.innings_number == number), None)
        if db.scalar(select(AISummary.id).where(AISummary.match_instance_id == instance_id,
                                                AISummary.summary_type == kind,
                                                AISummary.innings_id == innings_id)):
            return  # cached: never ask the AI twice
        _, stats = stats_for(event["match_id"], db, instance_id)
        teams = {i.innings_number: db.get(Team, i.batting_team_id).name for i in innings}
        facts = facts_text(teams, {number: stats[number]} if number else stats, event["data"].get("result"))
        text = ai_service.complete(SUMMARY_SYSTEM, facts, max_tokens=200, timeout=12)
        if not text or not ai_service.grounded(text, facts):
            text = facts.replace("\n", " ")  # fallback: the plain statistics
        db.add(AISummary(match_instance_id=instance_id, innings_id=innings_id,
                         summary_type=kind, summary_text=text[:2000]))
        db.commit()
    emit(event["match_id"], instance_id, "match_summary", {"summary_type": kind, "innings": number, "text": text})
