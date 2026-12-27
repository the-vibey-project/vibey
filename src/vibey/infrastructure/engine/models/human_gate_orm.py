# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class HumanGateOrm(VibeyOrmModel, table=True):
    __tablename__ = "human_gate"
    __table_args__ = (
        Index(
            "human_gate_open",
            "project_id",
            "raised_at",
            postgresql_where=text("answered_at IS NULL"),
        ),
    )

    gate_id: UUID = Field(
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
    job_id: UUID | None = Field(
        default=None,
        sa_column=Column(PostgresUUID(as_uuid=True), ForeignKey("job.id", ondelete="CASCADE")),
    )
    kind: str = Field(sa_column=Column(Text, nullable=False))
    prompt: str = Field(sa_column=Column(Text, nullable=False))
    options: list[Any] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    )
    default_answer: str | None = Field(default=None, sa_column=Column(Text))
    answer: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB))
    raised_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    timeout_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    answered_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    answered_by: str | None = Field(default=None, sa_column=Column(Text))
    answer_request_id: str | None = Field(default=None, sa_column=Column(Text))
