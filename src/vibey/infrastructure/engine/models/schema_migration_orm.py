# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Text,
    text,
)
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel
from vibey.infrastructure.engine.repositories.orm_models import OrmModels


class SchemaMigrationOrm(VibeyOrmModel, table=True):
    __tablename__ = "schema_migration"

    version: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    applied_at: datetime = Field(
        default_factory=OrmModels._utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    checksum: str = Field(sa_column=Column(Text, nullable=False))
