# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class HandoffOrm(VibeyOrmModel, table=True):
    __tablename__ = "handoff"
    __table_args__ = (CheckConstraint("to_seq >= from_seq", name="handoff_range_sane"),)

    handoff_id: UUID = Field(
        default_factory=uuid4,
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=text("gen_random_uuid()"),
        ),
    )
    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    cycle: int = Field(sa_column=Column(Integer, nullable=False))
    phase: str = Field(sa_column=Column(OrmModels.PHASE_ENUM, nullable=False))
    job_id: UUID | None = Field(
        default=None,
        sa_column=Column(PostgresUUID(as_uuid=True), ForeignKey("job.id", ondelete="SET NULL")),
    )
    from_engine: str | None = Field(default=None, sa_column=Column(Text))
    to_engine: str = Field(sa_column=Column(Text, nullable=False))
    reason: str = Field(sa_column=Column(Text, nullable=False))
    from_seq: int = Field(sa_column=Column(BigInteger, nullable=False))
    to_seq: int = Field(sa_column=Column(BigInteger, nullable=False))
    range_digest: str = Field(sa_column=Column(Text, nullable=False))
    envelope: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    gate_mode: str = Field(sa_column=Column(Text, nullable=False))
    gate_attempts: int = Field(
        default=1,
        sa_column=Column(Integer, nullable=False, server_default=text("1")),
    )
    gate_violations: list[Any] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    )
    accepted: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, server_default=text("false")),
    )
    created_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
