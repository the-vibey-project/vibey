# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DoctorFormat` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.postgres_status import PostgresStatus


@runtime_checkable
class DoctorFormatInterface(Protocol):
    @staticmethod
    def engine_line(engine_id: str, installed: bool, version: str | None, auth_ok: bool) -> str: ...

    @staticmethod
    def conformance_line(name: str, ok: bool, detail: str) -> str: ...

    @staticmethod
    def postgres_state(status: PostgresStatus) -> str: ...

    @classmethod
    def postgres_line(cls, status: PostgresStatus) -> str: ...

    @staticmethod
    def cluster_line(mark: str, name: str, detail: str) -> str: ...
