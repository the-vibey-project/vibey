# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class JobDependencyOrm(VibeyOrmModel, table=True):
    __tablename__ = "job_dependency"
    __table_args__ = (CheckConstraint("job_id <> depends_on_job_id", name="no_self_dep"),)

    job_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("job.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
    depends_on_job_id: UUID = Field(
        sa_column=Column(
            PostgresUUID(as_uuid=True),
            ForeignKey("job.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )
