# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime
from functools import partial
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class AcpSessionEventOrm(VibeyOrmModel, table=True):
    """One event of an ACP session's log, append-only by trigger (migration 0023)."""

    __tablename__ = "acp_session_event"
    __table_args__ = (
        CheckConstraint("seq >= 1", name="acp_session_event_seq_check"),
        CheckConstraint(
            "kind IN ('user_message','agent_message','tool_call','tool_call_update',"
            "'plan','mode','attach','title','closed')",
            name="acp_session_event_kind_check",
        ),
        Index("acp_session_event_kind", "session_id", "kind", "seq"),
    )

    session_id: str = Field(
        sa_column=Column(
            Text, ForeignKey("acp_session.session_id"), primary_key=True, nullable=False
        ),
    )
    seq: int = Field(sa_column=Column(BigInteger, primary_key=True, nullable=False))
    kind: str = Field(sa_column=Column(Text, nullable=False))
    payload: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    recorded_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
