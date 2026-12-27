# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import UTC, datetime
from functools import partial
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class LedgerSegmentOrm(VibeyOrmModel, table=True):
    """A sealed, verified copy of a run of one project's events (migrations 0026 and 0028)."""

    __tablename__ = "ledger_segment"
    __table_args__ = (
        CheckConstraint("first_seq >= 1 AND last_seq >= first_seq", name="ledger_segment_range"),
        CheckConstraint("codec <> ''", name="ledger_segment_codec"),
        CheckConstraint("digest ~ '^[0-9a-f]{64}$'", name="ledger_segment_digest"),
        CheckConstraint(
            "num_nulls(plaintext_digest, plaintext_bytes, prev_link, "
            "end_link, chain_scheme, event_digests) IN (0, 6)",
            name="ledger_segment_manifest",
        ),
        Index("ledger_segment_project_last", "project_id", "last_seq"),
    )

    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    first_seq: int = Field(sa_column=Column(BigInteger, primary_key=True, nullable=False))
    last_seq: int = Field(sa_column=Column(BigInteger, nullable=False))
    codec: str = Field(sa_column=Column(Text, nullable=False))
    digest: str = Field(sa_column=Column(Text, nullable=False))
    data: bytes = Field(sa_column=Column(LargeBinary, nullable=False))
    sealed_at: datetime = Field(
        default_factory=partial(datetime.now, UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    plaintext_digest: str | None = Field(default=None, sa_column=Column(Text))
    plaintext_bytes: int | None = Field(default=None, sa_column=Column(BigInteger))
    prev_link: str | None = Field(default=None, sa_column=Column(Text))
    end_link: str | None = Field(default=None, sa_column=Column(Text))
    chain_scheme: str | None = Field(default=None, sa_column=Column(Text))
    event_digests: list[list[object]] | None = Field(
        default=None, sa_column=Column(JSONB(none_as_null=True))
    )
