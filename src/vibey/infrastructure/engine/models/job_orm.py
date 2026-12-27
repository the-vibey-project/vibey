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
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class JobOrm(VibeyOrmModel, table=True):
    __tablename__ = "job"
    __table_args__ = (
        UniqueConstraint("project_id", "idempotency_key", name="job_idem_uniq"),
        CheckConstraint(
            "(state = 'leased') = (lease_owner IS NOT NULL AND lease_expires_at IS NOT NULL)",
            name="job_lease_consistent",
        ),
        CheckConstraint("bump_seq IS NULL OR bump_seq > 0", name="job_bump_seq_positive"),
        CheckConstraint("NOT bump_named OR bump_seq IS NOT NULL", name="job_bump_named_in_lane"),
        Index(
            "job_claim",
            "project_id",
            "bump_seq",
            "priority",
            "run_after",
            "id",
            postgresql_where=text("state = 'ready'"),
        ),
        Index("job_expiring", "lease_expires_at", postgresql_where=text("state = 'leased'")),
        Index("job_ready_dispatch", "dispatched_at", postgresql_where=text("state = 'ready'")),
    )

    id: UUID = Field(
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
    kind: str = Field(sa_column=Column(Text, nullable=False))
    state: str = Field(
        default="ready",
        sa_column=Column(OrmModels.JOB_STATE_ENUM, nullable=False, server_default=text("'ready'")),
    )
    priority: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default=text("0")),
    )
    work_item_id: str | None = Field(default=None, sa_column=Column(Text))
    payload: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    )
    requirement: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    )
    idempotency_key: str = Field(sa_column=Column(Text, nullable=False))
    attempts: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default=text("0")),
    )
    max_attempts: int = Field(
        default=7,
        sa_column=Column(Integer, nullable=False, server_default=text("7")),
    )
    run_after: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    lease_owner: str | None = Field(default=None, sa_column=Column(Text))
    lease_expires_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True))
    )
    assigned_engine: str | None = Field(default=None, sa_column=Column(Text))
    last_error: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB))
    created_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    bump_seq: int | None = Field(default=None, sa_column=Column(BigInteger))
    bump_named: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, server_default=text("false")),
    )
    dispatch_seq: int = Field(
        default=0,
        sa_column=Column(BigInteger, nullable=False, server_default=text("0")),
    )
    dispatched_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
