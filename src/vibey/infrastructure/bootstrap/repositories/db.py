# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import logging
import os
import threading
import time
from collections.abc import Callable, Generator
from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.db_interface import DbInterface
from vibey.infrastructure.bootstrap.services.failclose import Failclose


class Db(DbInterface):
    """Relational database access layer — SQLAlchemy 2 engine/session factory."""

    _logger = logging.getLogger(__name__)

    _engine: Any = None

    _sessionmaker: Any = None

    _lock = threading.Lock()

    @staticmethod
    def create_engine_from_env(
        *,
        dsn_env: str = "DATABASE_URL",
        engine_builder: Callable[..., Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Build a SQLAlchemy engine from ``DATABASE_URL`` (or custom env var)."""
        from sqlalchemy import create_engine  # type: ignore[import-untyped]

        dsn = Failclose.require_env(dsn_env)
        defaults: dict[str, Any] = {"pool_pre_ping": True, "future": True}
        defaults.update(kwargs)
        if not str(dsn).lower().startswith("sqlite"):
            defaults["pool_size"] = int(defaults.get("pool_size", 5))
            defaults["max_overflow"] = int(defaults.get("max_overflow", 10))
        return (engine_builder or create_engine)(dsn, **defaults)

    @staticmethod
    def get_engine(*, dsn_env: str = "DATABASE_URL", **kwargs: Any) -> Any:
        """Lazy singleton engine."""
        pass
        with Db._lock:
            if Db._engine is None:
                Db._engine = Db.create_engine_from_env(dsn_env=dsn_env, **kwargs)
                from sqlalchemy.orm import sessionmaker  # type: ignore[import-untyped]

                Db._sessionmaker = sessionmaker(bind=Db._engine, expire_on_commit=False)
            return Db._engine

    @staticmethod
    def get_sessionmaker(*, dsn_env: str = "DATABASE_URL", **kwargs: Any) -> Any:
        Db.get_engine(dsn_env=dsn_env, **kwargs)
        assert Db._sessionmaker is not None
        return Db._sessionmaker

    @staticmethod
    def get_db(*, dsn_env: str = "DATABASE_URL") -> Generator[Any, None, None]:
        """FastAPI-style session dependency — yields and always closes."""
        Session = Db.get_sessionmaker(dsn_env=dsn_env)
        session = Session()
        try:
            yield session
        finally:
            session.close()

    @staticmethod
    def db_health(*, dsn_env: str = "DATABASE_URL") -> dict[str, Any]:
        """Return ``{status, latency_ms}`` for health probes."""
        from sqlalchemy import text  # type: ignore[import-untyped]

        start = time.perf_counter()
        try:
            engine = Db.get_engine(dsn_env=dsn_env)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency = (time.perf_counter() - start) * 1000
            return {"status": "ok", "latency_ms": round(latency, 2)}
        except Exception as exc:
            return {"status": "error", "latency_ms": None, "error": str(exc)}

    @staticmethod
    def postgres_rls_statements(table: str, tenant_col: str = "tenant_id") -> list[str]:
        """Idempotent RLS DDL for multi-tenant Postgres tables."""
        return [
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;",
            f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;",
            f"""CREATE POLICY IF NOT EXISTS tenant_isolation ON {table}
            USING ({tenant_col} = current_setting('app.current_tenant_id', true));""",
        ]

    @staticmethod
    def _reset_db() -> None:
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError("_reset_db is test-only")
        pass
        with Db._lock:
            if Db._engine is not None:
                with contextlib.suppress(Exception):
                    Db._engine.dispose()
            Db._engine = None
            Db._sessionmaker = None
