# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime
from functools import partial
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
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


class SurfaceDeadLetterOrm(VibeyOrmModel, table=True):
    """One surface dead letter, open until a person answers it (migration 0024)."""

    __tablename__ = "surface_dead_letter"
    __table_args__ = (
        UniqueConstraint("surface", "dedupe_key", name="surface_dead_letter_dedupe"),
        CheckConstraint(
            "reason IN ('malformed','wrong_surface','delivery_limit','retries_exhausted',"
            "'failed','expired','outcome_unknown','key_reused')",
            name="surface_dead_letter_reason",
        ),
        CheckConstraint("char_length(detail) <= 2000", name="surface_dead_letter_detail_bounded"),
        CheckConstraint("attempts >= 0 AND delivery_count >= 0", name="surface_dead_letter_counts"),
        CheckConstraint(
            "(answered_at IS NULL) = (answered_by IS NULL)", name="surface_dead_letter_answer"
        ),
        Index(
            "surface_dead_letter_open",
            "surface",
            text("dead_lettered_at DESC"),
            postgresql_where=text("answered_at IS NULL"),
        ),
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
    surface: str = Field(sa_column=Column(Text, nullable=False))
    operation: str = Field(sa_column=Column(Text, nullable=False))
    op_id: str = Field(sa_column=Column(Text, nullable=False))
    request_id: str = Field(sa_column=Column(Text, nullable=False))
    dedupe_key: str = Field(sa_column=Column(Text, nullable=False))
    reason: str = Field(sa_column=Column(Text, nullable=False))
    detail: str = Field(
        default="", sa_column=Column(Text, nullable=False, server_default=text("''"))
    )
    attempts: int = Field(
        default=0, sa_column=Column(Integer, nullable=False, server_default=text("0"))
    )
    delivery_count: int = Field(
        default=0, sa_column=Column(Integer, nullable=False, server_default=text("0"))
    )
    instance: str = Field(sa_column=Column(Text, nullable=False))
    dead_lettered_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    recorded_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    request: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    retained: bool = Field(sa_column=Column(Boolean, nullable=False))
    answered_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    answered_by: str | None = Field(default=None, sa_column=Column(Text))
    requeue_request_id: str | None = Field(default=None, sa_column=Column(Text))
