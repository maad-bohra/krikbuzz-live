import asyncio

from app.websockets.manager import RoomManager


def test_events_reach_every_client_in_order():
    async def run():
        rooms = RoomManager()
        first, second = rooms.join("demo"), rooms.join("demo")
        other = rooms.join("other")
        for sequence in (1, 2, 3):
            rooms.publish_local("demo", {"sequence": sequence})
        return [[first.get_nowait()["sequence"] for _ in range(3)],
                [second.get_nowait()["sequence"] for _ in range(3)], other.empty()]

    assert asyncio.run(run()) == [[1, 2, 3], [1, 2, 3], True]


def test_slow_client_is_told_to_reconnect():
    async def run():
        rooms = RoomManager()
        queue = rooms.join("demo")
        for sequence in range(201):
            rooms.publish_local("demo", {"sequence": sequence})
        items = [queue.get_nowait() for _ in range(queue.qsize())]
        return items[-1]

    assert asyncio.run(run()) is None
