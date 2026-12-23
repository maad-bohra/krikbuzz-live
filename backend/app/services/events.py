from datetime import datetime, timezone

from app.models.event import MatchEvent


def envelope(public_id: str, instance_id: int, sequence: int, event_type: str,
             data: dict, stamp: datetime) -> dict:
    return {"type": event_type, "match_id": public_id, "match_instance_id": instance_id,
            "sequence": sequence, "timestamp": stamp.isoformat(), "data": data}


def add_event(db, match, instance_id: int, event_type: str, data: dict, outbox: list) -> dict:
    """Save an event with the next sequence number. The caller publishes `outbox` after commit."""
    match.last_sequence += 1
    stamp = datetime.now(timezone.utc)
    db.add(MatchEvent(match_id=match.id, match_instance_id=instance_id,
                      sequence_number=match.last_sequence, event_type=event_type,
                      payload=data, created_at=stamp))
    event = envelope(match.public_id, instance_id, match.last_sequence, event_type, data, stamp)
    outbox.append(event)
    return event
