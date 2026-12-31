# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class ProjectOrm(VibeyOrmModel, table=True):
    __tablename__ = "project"
    __table_args__ = (
        CheckConstraint(
            "cycle >= 1 AND cycle <= max_cycles + 1",
            name="project_cycle_bounded",
        ),
        # One LIVE project per checkout (migration 0021): an abandoned project, which
        # can never become live again, no longer holds its path.
        Index(
            "project_repo_live_uniq",
            "repo_path",
            unique=True,
            postgresql_where=text("phase NOT IN ('abandoned', 'done')"),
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
    name: str = Field(sa_column=Column(Text, nullable=False))
    repo_path: str = Field(sa_column=Column(Text, nullable=False))
    phase: str = Field(
        default="intake",
        sa_column=Column(OrmModels.PHASE_ENUM, nullable=False, server_default=text("'intake'")),
    )
    cycle: int = Field(
        default=1,
        sa_column=Column(Integer, nullable=False, server_default=text("1")),
    )
    max_cycles: int = Field(
        default=10,
        sa_column=Column(Integer, nullable=False, server_default=text("10")),
    )
    config: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False),
    )
    created_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
