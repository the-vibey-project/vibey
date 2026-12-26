# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Db` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DbInterface(Protocol):
    @staticmethod
    def create_engine_from_env(
        *, dsn_env: str = ..., engine_builder: Callable[..., Any] | None = None, **kwargs: Any
    ) -> Any:
        """Build a SQLAlchemy engine from ``DATABASE_URL`` (or custom env var)."""
        ...

    @staticmethod
    def get_engine(*, dsn_env: str = ..., **kwargs: Any) -> Any:
        """Lazy singleton engine."""
        ...

    @staticmethod
    def get_sessionmaker(*, dsn_env: str = ..., **kwargs: Any) -> Any: ...

    @staticmethod
    def get_db(*, dsn_env: str = ...) -> Generator[Any, None, None]:
        """FastAPI-style session dependency — yields and always closes."""
        ...

    @staticmethod
    def db_health(*, dsn_env: str = ...) -> dict[str, Any]:
        """Return ``{status, latency_ms}`` for health probes."""
        ...

    @staticmethod
    def postgres_rls_statements(table: str, tenant_col: str = ...) -> list[str]:
        """Idempotent RLS DDL for multi-tenant Postgres tables."""
        ...
