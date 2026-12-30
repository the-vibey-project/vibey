# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class EngineHealthOrm(VibeyOrmModel, table=True):
    __tablename__ = "engine_health"
    __table_args__ = (
        CheckConstraint(
            "capacity_state IS DISTINCT FROM 'CreditsExhausted' OR resets_at IS NULL",
            name="credits_never_have_a_deadline",
        ),
    )

    project_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    engine_id: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    installed: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, server_default=text("false")),
    )
    version: str | None = Field(default=None, sa_column=Column(Text))
    conformance_ok: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, server_default=text("false")),
    )
    conformance_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    auth_ok_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    circuit: str = Field(
        default="closed",
        sa_column=Column(
            OrmModels.CIRCUIT_STATE_ENUM, nullable=False, server_default=text("'closed'")
        ),
    )
    capacity_state: str | None = Field(default=None, sa_column=Column(Text))
    resets_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    probe_next_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    probe_attempt: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default=text("0")),
    )
    consecutive_fail: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default=text("0")),
    )
    ewma_failure: float = Field(
        default=0.0,
        sa_column=Column(Float, nullable=False, server_default=text("0.0")),
    )
    cost_usd_cycle: Decimal = Field(
        default=Decimal("0"),
        sa_column=Column(Numeric(12, 4), nullable=False, server_default=text("0")),
    )
    selected_count: int = Field(
        default=0,
        sa_column=Column(BigInteger, nullable=False, server_default=text("0")),
    )
    auth_detail: str | None = Field(default=None, sa_column=Column(Text))
