import json
import logging

import redis

from app.core.config import settings

log = logging.getLogger(__name__)
client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)


local_broadcast = None  # set at startup when the API and simulator share one process


def publish(events: list[dict]) -> None:
    """Send saved events to every API server. A miss is repaired by the client's replay."""
    for event in events:
        if local_broadcast is not None:  # one process: hand it straight to the connected fans
            local_broadcast(event)
            continue
        try:
            client.publish(f"match:{event['match_id']}", json.dumps(event))
        except redis.RedisError:
            log.warning("Could not publish event %s", event["sequence"])


def allow(user_id: int, limit: int = 5, window: int = 10, bucket: str = "chat") -> bool:
    """At most `limit` chat messages per `window` seconds. If Redis is down we allow, and log it."""
    try:
        key = f"rl:{bucket}:{user_id}"
        count = client.incr(key)
        if count == 1:
            client.expire(key, window)
        return count <= limit
    except redis.RedisError:
        log.warning("Rate limiter unavailable, allowing message")
        return True
