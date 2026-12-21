# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Column,
    ForeignKey,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class EventSeqOrm(VibeyOrmModel, table=True):
    __tablename__ = "event_seq"

    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    next_seq: int = Field(
        default=1,
        sa_column=Column(BigInteger, nullable=False, server_default=text("1")),
    )
