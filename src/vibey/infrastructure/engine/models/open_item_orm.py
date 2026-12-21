# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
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


class OpenItemOrm(VibeyOrmModel, table=True):
    __tablename__ = "open_item"
    __table_args__ = (
        Index(
            "open_item_open",
            "project_id",
            "kind",
            postgresql_where=text("closed_seq IS NULL AND superseded_by IS NULL"),
        ),
        Index("open_item_norm", "project_id", "kind", "normalized"),
    )

    item_id: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    kind: str = Field(sa_column=Column(OrmModels.OPEN_KIND_ENUM, nullable=False))
    opened_seq: int = Field(sa_column=Column(BigInteger, nullable=False))
    closed_seq: int | None = Field(default=None, sa_column=Column(BigInteger))
    superseded_by: str | None = Field(
        default=None,
        sa_column=Column(Text, ForeignKey("open_item.item_id")),
    )
    blocking: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, server_default=text("false")),
    )
    severity: str | None = Field(default=None, sa_column=Column(Text))
    ambiguity: str | None = Field(default=None, sa_column=Column(Text))
    body: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    normalized: str = Field(sa_column=Column(Text, nullable=False))
