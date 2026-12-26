# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The outbox relation as a SQLAlchemy Core table."""

from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from vibey.infrastructure.bootstrap.repositories.interfaces.outbox_table_interface import (
    OutboxTableInterface,
)
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox


class OutboxTable(OutboxTableInterface):
    """Holds no state, so a caller builds one wherever it needs a table."""

    def build(
        self, name: str = "outbox", *, tracked: bool = False, metadata: MetaData | None = None
    ) -> Table:
        """`tracked` adds `claimed_at`, which a stale claim is found by, and checks the status."""
        Outbox._validate_identifier(name)
        columns: list[Column[Any] | CheckConstraint] = [
            Column("id", Uuid(as_uuid=True), primary_key=True),
            Column("idempotency_key", Text, unique=True, nullable=False),
            Column("payload", JSONB, nullable=False),
            Column("status", Text, nullable=False, server_default=text("'pending'")),
            Column("attempt_count", Integer, nullable=False, server_default=text("0")),
            Column("last_error", Text),
            Column(
                "created_at", DateTime(timezone=True), nullable=False, server_default=func.now()
            ),
            Column("sent_at", DateTime(timezone=True)),
        ]
        if tracked:
            statuses = ", ".join(
                f"'{status}'"
                for status in (
                    Outbox.STATUS_PENDING,
                    Outbox.STATUS_SENDING,
                    Outbox.STATUS_SENT,
                    Outbox.STATUS_FAILED,
                )
            )
            columns.append(Column("claimed_at", DateTime(timezone=True)))
            columns.append(CheckConstraint(f"status IN ({statuses})", name=f"{name}_status"))
        return Table(name, MetaData() if metadata is None else metadata, *columns)
