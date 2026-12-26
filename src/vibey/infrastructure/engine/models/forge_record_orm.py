# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, Index, Text, UniqueConstraint
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class ForgeRecordOrm(VibeyOrmModel, table=True):
    """One sealed forge record (migration 0027)."""

    __tablename__ = "forge_record"
    __table_args__ = (
        UniqueConstraint(
            "forge", "repository", "forge_class", "position", name="forge_record_chain"
        ),
        CheckConstraint("position >= 1", name="forge_record_position"),
        CheckConstraint("(position = 1) = (prev IS NULL)", name="forge_record_head"),
        CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$' AND payload_sha256 ~ '^[0-9a-f]{64}$'",
            name="forge_record_digests",
        ),
        Index(
            "forge_record_object",
            "forge",
            "repository",
            "forge_class",
            "native_id",
            "captured_at",
        ),
    )

    sha256: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    forge: str = Field(sa_column=Column(Text, nullable=False))
    repository: str = Field(sa_column=Column(Text, nullable=False))
    forge_class: str = Field(sa_column=Column(Text, nullable=False))
    position: int = Field(sa_column=Column(BigInteger, nullable=False))
    native_class: str = Field(sa_column=Column(Text, nullable=False))
    native_id: str = Field(sa_column=Column(Text, nullable=False))
    captured_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    payload_sha256: str = Field(sa_column=Column(Text, nullable=False))
    prev: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    record: str = Field(sa_column=Column(Text, nullable=False))
