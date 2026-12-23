from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import current_user
from app.db.database import get_db
from app.models.push import PushSubscription
from app.models.user import User

router = APIRouter(prefix="/api/push", tags=["push"])


class Keys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=600)
    keys: Keys


@router.get("/public-key")
def public_key():
    if not (settings.vapid_public_key and settings.vapid_private_key):
        raise HTTPException(503, {"error": "push_not_configured", "message": "Notifications are not set up on this server."})
    return {"key": settings.vapid_public_key}


@router.post("/subscribe", status_code=204)
def subscribe(body: SubscriptionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if row is None:
        row = PushSubscription(endpoint=body.endpoint)
        db.add(row)
    row.user_id, row.p256dh, row.auth = user.id, body.keys.p256dh, body.keys.auth
    db.commit()


@router.delete("/subscribe", status_code=204)
def unsubscribe(endpoint: str = Query(max_length=600), user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    db.execute(delete(PushSubscription).where(PushSubscription.endpoint == endpoint,
                                              PushSubscription.user_id == user.id))
    db.commit()
