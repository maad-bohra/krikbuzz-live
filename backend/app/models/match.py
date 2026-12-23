

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def team_fk():
    return ForeignKey("teams.id")


def created():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    abbreviation: Mapped[str] = mapped_column(String(5))
    logo_url: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = created()


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (UniqueConstraint("team_id", "batting_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    team_id: Mapped[int] = mapped_column(team_fk())
    player_role: Mapped[str] = mapped_column(String(20))
    batting_order: Mapped[int]


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(40), unique=True)
    team_a_id: Mapped[int] = mapped_column(team_fk())
    team_b_id: Mapped[int] = mapped_column(team_fk())
    format: Mapped[str] = mapped_column(String(10), default="T20")
    overs_limit: Mapped[int] = mapped_column(default=20)
    status: Mapped[str] = mapped_column(String(20), default="live")
    current_instance_id: Mapped[int | None]
    last_sequence: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = created()


class MatchInstance(Base):
    __tablename__ = "match_instances"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("matches.id"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="live")
    batting_team_id: Mapped[int] = mapped_column(team_fk())
    bowling_team_id: Mapped[int] = mapped_column(team_fk())
    current_innings: Mapped[int] = mapped_column(default=1)
    target: Mapped[int | None]
    winner_team_id: Mapped[int | None] = mapped_column(team_fk())
    result: Mapped[str | None] = mapped_column(String(120))
    started_at: Mapped[datetime] = created()
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_instance_id", "innings_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_instance_id: Mapped[int] = mapped_column(
        ForeignKey("match_instances.id")
    )
    innings_number: Mapped[int]
    batting_team_id: Mapped[int] = mapped_column(team_fk())
    bowling_team_id: Mapped[int] = mapped_column(team_fk())
    total_runs: Mapped[int] = mapped_column(default=0)
    wickets: Mapped[int] = mapped_column(default=0)
    legal_balls: Mapped[int] = mapped_column(default=0)
    extras: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(20), default="live")


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("match_instance_id", "sequence_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_instance_id: Mapped[int] = mapped_column(
        ForeignKey("match_instances.id")
    )
    innings_id: Mapped[int] = mapped_column(
        ForeignKey("innings.id"), index=True
    )
    sequence_number: Mapped[int]
    over_number: Mapped[int]
    delivery_number: Mapped[int]
    striker_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    non_striker_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    bowler_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    batter_runs: Mapped[int]
    extra_runs: Mapped[int]
    extra_type: Mapped[str | None] = mapped_column(String(10))
    wicket: Mapped[bool]
    dismissed_player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id")
    )
    commentary: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = created()
