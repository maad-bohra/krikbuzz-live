"""Standalone: python -m app.workers.simulator_worker. Or set RUN_SIMULATOR=true to run inside the API."""
import json
import logging
import threading

import redis
from sqlalchemy import select

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.match import Match
from app.services.ai_tasks import schedule
from app.services.push_tasks import notify
from app.services.simulator import ensure_demo, tick

log = logging.getLogger(__name__)


def run(stop: threading.Event) -> None:
    client = redis.Redis.from_url(settings.redis_url)
    locks: dict = {}
    with SessionLocal() as db:
        ensure_demo(db)
    log.info("Simulator started")
    try:
        while not stop.is_set():
            try:
                with SessionLocal() as db:
                    live = list(db.scalars(select(Match.public_id).where(Match.status == "live")))
            except Exception:
                log.exception("Could not list live matches")
                live = []
            for match_id in live:  # paused, stopped and scheduled matches are skipped
                try:
                    lock = locks.setdefault(match_id, client.lock(f"lock:sim:{match_id}", timeout=15))
                    if lock.owned() or lock.acquire(blocking=False):
                        lock.reacquire()  # only the lock owner bowls, even with several servers
                        with SessionLocal() as db:
                            events = tick(db, match_id)  # saved and committed first
                        for event in events:             # then broadcast
                            client.publish(f"match:{event['match_id']}", json.dumps(event))
                        schedule(events)  # AI runs in the background and never delays the next ball
                        notify(events)    # so do wicket notifications
                except Exception:
                    log.exception("Simulator step failed for %s", match_id)
            stop.wait(settings.simulator_interval)
    finally:
        for lock in locks.values():
            try:
                if lock.owned():
                    lock.release()
            except redis.RedisError:
                pass
        log.info("Simulator stopped")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()
    try:
        run(stop)
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":
    main()
