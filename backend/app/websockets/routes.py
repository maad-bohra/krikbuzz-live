import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, WebSocket
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api.matches import scoreboard
from app.db.database import SessionLocal
from app.models.event import MatchEvent
from app.models.match import Match
from app.services.events import envelope
from app.websockets.manager import manager

router = APIRouter()
log = logging.getLogger(__name__)
MAX_REPLAY = 500


def load_catchup(match_id: str, since: int | None):
    """Return (snapshot, missed_events, last_sequence), or None if the match is unknown."""
    with SessionLocal() as db:
        match = db.scalar(select(Match).where(Match.public_id == match_id))
        if match is None:
            return None
        last = match.last_sequence
        if since is not None and 0 <= since <= last and last - since <= MAX_REPLAY:
            rows = db.scalars(select(MatchEvent).where(
                MatchEvent.match_id == match.id, MatchEvent.sequence_number > since)
                .order_by(MatchEvent.sequence_number)).all()
            if len(rows) == last - since:  # nothing missing from the history
                return None, [envelope(match_id, r.match_instance_id, r.sequence_number,
                                       r.event_type, r.payload, r.created_at) for r in rows], last
        try:
            data = scoreboard(match_id, db)
        except HTTPException:
            data = {}
        stamp = datetime.now(timezone.utc)
        return envelope(match_id, match.current_instance_id or 0, last,
                        "match_snapshot", data, stamp), [], last


async def ignore_incoming(ws: WebSocket) -> None:
    try:
        while True:
            await ws.receive_text()
    except Exception:
        return


@router.websocket("/ws/matches/{match_id}")
async def match_socket(ws: WebSocket, match_id: str, since: int | None = None):
    await ws.accept()
    queue = manager.join(match_id)  # join first, so nothing slips through during replay
    reader = asyncio.create_task(ignore_incoming(ws))
    try:
        catchup = await run_in_threadpool(load_catchup, match_id, since)
        if catchup is None:
            await ws.send_json({"type": "error", "data": {"error": "match_not_found"}})
            await ws.close(code=4404)
            return
        snapshot, missed, last = catchup
        sent = since
        if snapshot:
            await ws.send_json(snapshot)
            sent = last
        for event in missed:
            await ws.send_json(event)
            sent = event["sequence"]
        while True:
            getter = asyncio.create_task(queue.get())
            await asyncio.wait({getter, reader}, return_when=asyncio.FIRST_COMPLETED)
            if reader.done():
                getter.cancel()
                break
            event = getter.result()
            if event is None:
                await ws.close(code=1013)
                break
            if event["sequence"] > sent:  # skips duplicates
                await ws.send_json(event)
                sent = event["sequence"]
    except Exception:
        log.info("Client left %s", match_id)
    finally:
        reader.cancel()
        manager.leave(match_id, queue)
