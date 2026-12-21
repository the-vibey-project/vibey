# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    Column,
    ForeignKey,
    Integer,
    SmallInteger,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class WorkItemOrm(VibeyOrmModel, table=True):
    __tablename__ = "work_item"

    item_id: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    cycle: int = Field(sa_column=Column(Integer, primary_key=True, nullable=False))
    title: str = Field(sa_column=Column(Text, nullable=False))
    state: str = Field(
        default="pending",
        sa_column=Column(
            OrmModels.WORK_ITEM_STATE_ENUM, nullable=False, server_default=text("'pending'")
        ),
    )
    acceptance_ids: list[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'")),
    )
    depends_on: list[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'")),
    )
    branch: str | None = Field(default=None, sa_column=Column(Text))
    worktree_path: str | None = Field(default=None, sa_column=Column(Text))
    attempt: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default=text("0")),
    )
    current_effort: int = Field(
        default=1,
        sa_column=Column(SmallInteger, nullable=False, server_default=text("1")),
    )
    last_engine: str | None = Field(default=None, sa_column=Column(Text))
    verification: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    )
    blocked_reason: str | None = Field(default=None, sa_column=Column(Text))
