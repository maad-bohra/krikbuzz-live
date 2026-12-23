from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AISummary(Base):
    __tablename__ = "ai_summaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    match_instance_id: Mapped[int] = mapped_column(ForeignKey("match_instances.id"), index=True)
    innings_id: Mapped[int | None] = mapped_column(ForeignKey("innings.id"))
    summary_type: Mapped[str] = mapped_column(String(10))  # "innings" or "match"
    summary_text: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
