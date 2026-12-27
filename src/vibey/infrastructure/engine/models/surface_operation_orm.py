# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime
from functools import partial
from typing import Any

from sqlalchemy import CheckConstraint, Column, DateTime, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class SurfaceOperationOrm(VibeyOrmModel, table=True):
    """The intent record of one guarded surface operation (migration 0024)."""

    __tablename__ = "surface_operation"
    __table_args__ = (
        CheckConstraint(
            "state IN ('started','done','failed','parked')", name="surface_operation_state"
        ),
        CheckConstraint("attempts >= 1", name="surface_operation_attempts"),
        CheckConstraint("char_length(detail) <= 2000", name="surface_operation_detail_bounded"),
    )

    surface: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    op_id: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    operation: str = Field(sa_column=Column(Text, nullable=False))
    request_digest: str = Field(sa_column=Column(Text, nullable=False))
    state: str = Field(sa_column=Column(Text, nullable=False))
    result: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB))
    detail: str = Field(
        default="", sa_column=Column(Text, nullable=False, server_default=text("''"))
    )
    request_id: str = Field(sa_column=Column(Text, nullable=False))
    instance: str = Field(sa_column=Column(Text, nullable=False))
    attempts: int = Field(
        default=1, sa_column=Column(Integer, nullable=False, server_default=text("1"))
    )
    created_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
