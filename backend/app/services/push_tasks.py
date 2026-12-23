"""Wicket notifications, sent from a small thread pool so the simulator never waits."""
import json
import logging
from concurrent.futures import ThreadPoolExecutor

from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import delete, select

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.push import PushSubscription

log = logging.getLogger(__name__)
pool = ThreadPoolExecutor(max_workers=4)


def wicket_payload(event: dict) -> dict:
    d = event["data"]
    return {"title": "WICKET!", "url": "/live",
            "body": f"{d['batter']} is out! {d['bowler']} strikes. {d['total_runs']}/{d['total_wickets']} after {d['overs']} overs."}


def notify(events: list[dict]) -> None:
    if not (settings.vapid_public_key and settings.vapid_private_key):
        return
    for event in events:
        if event["type"] == "ball_update" and event["data"]["wicket"]:
            pool.submit(send_all, wicket_payload(event))


def send_all(payload: dict) -> None:
    try:
        vapid = Vapid.from_raw(settings.vapid_private_key.encode())
        with SessionLocal() as db:
            dead = []
            for sub in db.scalars(select(PushSubscription)):
                try:
                    webpush({"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                            data=json.dumps(payload), vapid_private_key=vapid,
                            vapid_claims={"sub": settings.vapid_subject}, ttl=60, timeout=5)
                except WebPushException as err:
                    status = getattr(err.response, "status_code", None)
                    if status in (404, 410):  # the browser dropped this subscription
                        dead.append(sub.id)
                    else:
                        log.warning("Push failed (%s)", status)
                except Exception:
                    log.warning("Push failed")
            if dead:
                db.execute(delete(PushSubscription).where(PushSubscription.id.in_(dead)))
                db.commit()
    except Exception:
        log.exception("Push job failed")
