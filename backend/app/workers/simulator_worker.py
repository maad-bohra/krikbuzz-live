"""Run with: python -m app.workers.simulator_worker"""
import json
import logging
import os
import time

import redis

from app.core.config import settings
from app.db.database import SessionLocal
from app.services.ai_tasks import schedule
from app.services.simulator import ensure_demo, tick

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def main() -> None:
    interval = float(os.getenv("SIMULATOR_INTERVAL", "3"))
    client = redis.Redis.from_url(settings.redis_url)
    lock = client.lock("lock:sim:demo", timeout=15)
    with SessionLocal() as db:
        ensure_demo(db)
    log.info("Simulator started")
    try:
        while True:
            try:
                if lock.owned() or lock.acquire(blocking=False):
                    lock.reacquire()  # only the lock owner bowls
                    with SessionLocal() as db:
                        events = tick(db)  # saved and committed first
                    for event in events:   # then broadcast
                        client.publish(f"match:{event['match_id']}", json.dumps(event))
                    schedule(events)  # AI runs in the background and never delays the next ball
            except Exception:
                log.exception("Simulator step failed")
            time.sleep(interval)
    except KeyboardInterrupt:
        if lock.owned():
            lock.release()
        log.info("Simulator stopped")


if __name__ == "__main__":
    main()
