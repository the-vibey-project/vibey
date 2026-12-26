# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, Text
from sqlmodel import Field

from vibey.infrastructure.engine.models.vibey_orm_model import VibeyOrmModel


class ForgeCaptureOrm(VibeyOrmModel, table=True):
    """One completed capture's manifest (migration 0027)."""

    __tablename__ = "forge_capture"
    __table_args__ = (CheckConstraint("position >= 1", name="forge_capture_position"),)

    forge: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    repository: str = Field(sa_column=Column(Text, primary_key=True, nullable=False))
    position: int = Field(sa_column=Column(BigInteger, primary_key=True, nullable=False))
    captured_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    manifest: str = Field(sa_column=Column(Text, nullable=False))
