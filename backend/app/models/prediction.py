from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (UniqueConstraint("user_id", "match_instance_id", "innings_id", "target_over"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    match_instance_id: Mapped[int] = mapped_column(ForeignKey("match_instances.id"))
    innings_id: Mapped[int] = mapped_column(ForeignKey("innings.id"), index=True)
    target_over: Mapped[int]  # counted from 0
    predicted_category: Mapped[str] = mapped_column(String(5))
    actual_category: Mapped[str | None] = mapped_column(String(5))
    points_awarded: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
