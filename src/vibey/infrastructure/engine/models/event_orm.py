# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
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


class EventOrm(VibeyOrmModel, table=True):
    __tablename__ = "event"
    __table_args__ = (
        UniqueConstraint("event_id", "seq", name="event_id_seq_uniq"),
        Index("event_project_seq", "project_id", "seq"),
        Index("event_kind", "project_id", "kind", "seq"),
        Index("event_correlation", "correlation_id", "seq"),
        Index(
            "event_payload_gin",
            "payload",
            postgresql_using="gin",
            postgresql_ops={"payload": "jsonb_path_ops"},
        ),
        Index("event_digest", "digest"),
        Index("event_project_produced_at", "project_id", "produced_at"),
        Index("event_project_engine", "project_id", "engine_id", "seq"),
        {"postgresql_partition_by": "RANGE (seq)"},
    )

    event_id: UUID = Field(
        default_factory=uuid4,
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            nullable=False,
            server_default=text("gen_random_uuid()"),
        ),
    )
    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    seq: int = Field(sa_column=Column(BigInteger, primary_key=True, nullable=False))
    cycle: int = Field(sa_column=Column(Integer, nullable=False))
    phase: str = Field(sa_column=Column(OrmModels.PHASE_ENUM, nullable=False))
    kind: str = Field(sa_column=Column(Text, nullable=False))
    engine_id: str | None = Field(default=None, sa_column=Column(Text))
    job_id: UUID | None = Field(default=None, sa_column=Column(PostgresUUID(as_uuid=True)))
    causation_id: UUID | None = Field(default=None, sa_column=Column(PostgresUUID(as_uuid=True)))
    correlation_id: UUID = Field(sa_column=Column(PostgresUUID(as_uuid=True), nullable=False))
    provenance: str = Field(
        default="agent",
        sa_column=Column(OrmModels.PROVENANCE_ENUM, nullable=False, server_default=text("'agent'")),
    )
    produced_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    digest: str = Field(sa_column=Column(Text, nullable=False))
