# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime
from functools import partial

from sqlalchemy import Column, DateTime, Index, Text, text
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class AcpSessionOrm(VibeyOrmModel, table=True):
    """One ACP session, append-only by trigger (migration 0023)."""

    __tablename__ = "acp_session"
    __table_args__ = (Index("acp_session_created_by", "created_by", "cwd"),)

    session_id: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    cwd: str = Field(sa_column=Column(Text, nullable=False))
    created_by: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
