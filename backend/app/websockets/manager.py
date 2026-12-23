import asyncio
import json
import logging

import redis.asyncio as aioredis

from app.core.config import settings

log = logging.getLogger(__name__)


class RoomManager:
    """One room per match; each connection gets its own queue."""

    def __init__(self) -> None:
        self.rooms: dict[str, set[asyncio.Queue]] = {}

    def join(self, match_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        self.rooms.setdefault(match_id, set()).add(queue)
        return queue

    def leave(self, match_id: str, queue: asyncio.Queue) -> None:
        self.rooms.get(match_id, set()).discard(queue)

    def publish_local(self, match_id: str, event: dict) -> None:
        for queue in list(self.rooms.get(match_id, ())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:  # slow client: make it reconnect and replay
                queue.get_nowait()
                queue.put_nowait(None)

    @property
    def connection_count(self) -> int:
        return sum(len(room) for room in self.rooms.values())


manager = RoomManager()


async def redis_listener() -> None:
    """Hands every event published by the simulator to this server's clients."""
    while True:
        try:
            client = aioredis.Redis.from_url(settings.redis_url)
            pubsub = client.pubsub()
            await pubsub.psubscribe("match:*")
            async for message in pubsub.listen():
                if message["type"] == "pmessage":
                    channel = message["channel"].decode().split(":", 1)[1]
                    manager.publish_local(channel, json.loads(message["data"]))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Redis listener lost, retrying")
            await asyncio.sleep(2)
