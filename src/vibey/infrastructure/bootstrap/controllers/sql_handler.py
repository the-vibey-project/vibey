# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Relational database logging transport — SQLAlchemy Core INSERT shipper."""

from __future__ import annotations

import contextlib
import json
import logging
from datetime import UTC, datetime
from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.sql_handler_interface import (
    SqlHandlerInterface,
)
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.repositories.interfaces.sql_engine_factory_interface import (
    SqlEngineFactoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.sql_engine_factory import SqlEngineFactory
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter


class SqlHandler(_BufferedShipper, SqlHandlerInterface):
    """Buffered handler that ships log records to a relational database table."""

    _COUNTER_FLUSHES = "sql.transport.flushes"

    _TOP_LEVEL_KEYS = frozenset({"timestamp", "level", "logger", "message", "correlation_id"})

    @staticmethod
    def _extract_row(record: logging.LogRecord, formatted_json: str) -> dict[str, Any]:
        try:
            doc: dict[str, Any] = json.loads(formatted_json)
        except Exception:
            return {
                "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "correlation_id": None,
                "extra": {},
            }

        extra = {k: v for k, v in doc.items() if k not in SqlHandler._TOP_LEVEL_KEYS}
        return {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": doc.get("level", record.levelname),
            "logger": doc.get("logger", record.name),
            "message": doc.get("message", record.getMessage()),
            "correlation_id": doc.get("correlation_id") or None,
            "extra": extra,
        }

    _THREAD_NAME = "sql-transport"

    def __init__(
        self,
        *,
        dsn: str,
        table: str = "app_logs",
        pool_size: int = 2,
        batch_size: int = 200,
        flush_interval: float = 5.0,
        max_buffer: int = 10_000,
        create_table: bool = False,
        engine_factory: SqlEngineFactoryInterface | None = None,
    ) -> None:
        super().__init__(
            counter_prefix="sql",
            batch_size=batch_size,
            flush_interval=flush_interval,
            max_buffer=max_buffer,
        )
        self._table_name = table
        self.batch_size = self._batch_size
        self.flush_interval = flush_interval

        self.setFormatter(JsonLogFormatter())
        self.addFilter(CorrelationFilter())

        self._engine, self._insert_stmt, self._ddl = SqlHandler._build_engine(
            dsn=dsn,
            table=table,
            pool_size=pool_size,
            engine_factory=engine_factory or SqlEngineFactory(),
        )

        if create_table:
            try:
                self.ensure_table()
            except Exception:
                logging.getLogger(__name__).debug(
                    "sql transport: ensure_table() failed — table may not exist",
                    exc_info=True,
                )

    def ensure_table(self) -> None:
        from sqlalchemy import text  # type: ignore[import-untyped]

        with self._engine.begin() as conn:
            conn.execute(text(self._ddl))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            formatted = self.format(record)
            row = SqlHandler._extract_row(record, formatted)
            line = json.dumps(row, default=str)
            maxlen = self._buffer.maxlen or 0
            with self._lock:
                was_full = maxlen > 0 and len(self._buffer) >= maxlen
                self._buffer.append(line)
                current_size = len(self._buffer)
            if was_full:
                Counters.bump_counter("sql.transport.dropped")
            if current_size >= self._batch_size:
                self._flush_now.set()
        except Exception:
            self.handleError(record)

    def _on_close(self) -> None:
        with contextlib.suppress(Exception):
            self._engine.dispose()

    def _ship(self, batch: list[str]) -> ShipResult:
        rows: list[dict[str, Any]] = []
        for line in batch:
            try:
                rows.append(json.loads(line))
            except (ValueError, TypeError):
                continue
        if not rows:
            return ShipResult(ok=True, count=0)

        Counters.bump_counter(SqlHandler._COUNTER_FLUSHES)
        params = [
            {
                "ts": r["ts"],
                "level": r["level"],
                "logger": r["logger"],
                "message": r["message"],
                "correlation_id": r["correlation_id"],
                "extra": json.dumps(r["extra"], default=repr) if r["extra"] else "{}",
            }
            for r in rows
        ]

        try:
            with self._engine.begin() as conn:
                conn.execute(self._insert_stmt, params)
            return ShipResult(ok=True, count=len(rows))
        except Exception:
            return ShipResult(ok=False, count=0)

    @staticmethod
    def _build_engine(
        *,
        dsn: str,
        table: str,
        pool_size: int,
        engine_factory: SqlEngineFactoryInterface,
    ) -> tuple[Any, Any, str]:
        from sqlalchemy import (  # type: ignore[import-untyped]
            Column,
            MetaData,
            String,
            Table,
            Text,
        )
        from sqlalchemy import text as sa_text  # type: ignore[import-untyped]

        _dsn_lower = str(dsn).lower()
        _is_sqlite = _dsn_lower.startswith("sqlite")
        _pool_kwargs: dict[str, Any] = {"pool_pre_ping": True}
        if not _is_sqlite:
            _pool_kwargs["pool_size"] = pool_size
            _pool_kwargs["max_overflow"] = 0
            _pool_kwargs["pool_timeout"] = 10

        engine = engine_factory.create(dsn, **_pool_kwargs)
        dialect_name = engine.dialect.name
        if dialect_name == "postgresql":
            try:
                from sqlalchemy.dialects.postgresql import JSONB  # type: ignore[import-untyped]

                extra_col_type: Any = JSONB
            except Exception:
                from sqlalchemy import JSON  # type: ignore[import-untyped]

                extra_col_type = JSON
        else:
            from sqlalchemy import JSON  # type: ignore[import-untyped]

            extra_col_type = JSON

        metadata = MetaData()
        Table(
            table,
            metadata,
            Column("ts", Text, nullable=False),
            Column("level", String(16), nullable=False),
            Column("logger", Text, nullable=False),
            Column("message", Text, nullable=False),
            Column("correlation_id", Text, nullable=True),
            Column("extra", extra_col_type, nullable=True),
        )

        SqlHandler._validate_identifier(table)
        insert_sql = (
            f"INSERT INTO {table} "  # nosec B608
            "(ts, level, logger, message, correlation_id, extra) "
            "VALUES (:ts, :level, :logger, :message, :correlation_id, :extra)"
        )
        insert_stmt = sa_text(insert_sql)

        extra_col_ddl = "extra JSONB" if dialect_name == "postgresql" else "extra JSON"

        ddl = (
            f"CREATE TABLE IF NOT EXISTS {table} ("
            "ts TEXT NOT NULL, "
            "level TEXT NOT NULL, "
            "logger TEXT NOT NULL, "
            "message TEXT NOT NULL, "
            "correlation_id TEXT, "
            f"{extra_col_ddl}"
            ")"
        )

        return engine, insert_stmt, ddl

    @staticmethod
    def _validate_identifier(name: str) -> None:
        import re

        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", name):
            raise ValueError(
                f"SQL_LOG_TABLE {name!r} is not a valid SQL identifier. "
                "Use only letters, digits, and underscores (max 63 chars, must start with a letter or underscore)."
            )

    @staticmethod
    def make_sql_handler(
        engine_factory: SqlEngineFactoryInterface | None = None,
    ) -> logging.Handler | None:
        dsn = Failclose.fail_open_env("SQL_LOG_DSN")
        if not dsn:
            return None

        table = Failclose.optional_env("SQL_LOG_TABLE") or "app_logs"
        create_table = Failclose.optional_env("SQL_LOG_CREATE_TABLE") == "1"
        pool_size = SqlHandler._int_env("SQL_LOG_POOL_SIZE", 2)
        batch_size = SqlHandler._int_env("SQL_LOG_BATCH_SIZE", 200)
        flush_interval = SqlHandler._float_env("SQL_LOG_FLUSH_INTERVAL", 5.0)
        max_buffer = SqlHandler._int_env("SQL_LOG_MAX_BUFFER", 10_000)

        try:
            return SqlHandler(
                dsn=dsn,
                table=table,
                pool_size=pool_size,
                batch_size=batch_size,
                flush_interval=flush_interval,
                max_buffer=max_buffer,
                create_table=create_table,
                engine_factory=engine_factory,
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "SQL_LOG_DSN is set but the [sqllog] extra (sqlalchemy) is not "
                "installed — sql transport disabled.",
            )
            return None
        except ValueError as exc:
            logging.getLogger(__name__).warning("sql transport: configuration error — %s", exc)
            return None
        except Exception:
            logging.getLogger(__name__).debug(
                "sql transport: failed to initialise engine — transport disabled",
                exc_info=True,
            )
            return None

    @staticmethod
    def _int_env(name: str, default: int) -> int:
        raw = Failclose.optional_env(name)
        try:
            return int(raw) if raw else default
        except ValueError:
            return default

    @staticmethod
    def _float_env(name: str, default: float) -> float:
        raw = Failclose.optional_env(name)
        try:
            return float(raw) if raw else default
        except ValueError:
            return default
