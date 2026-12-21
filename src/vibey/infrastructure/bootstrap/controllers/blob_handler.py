# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Azure Blob Storage logging transport — buffered NDJSON shipper."""

from __future__ import annotations

import contextlib
import logging
import socket
import threading
from datetime import UTC, datetime
from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.blob_handler_interface import (
    BlobHandlerInterface,
)
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter


class BlobHandler(_BufferedShipper, BlobHandlerInterface):
    """Buffered handler that ships NDJSON log records to Azure Blob Storage."""

    _COUNTER_POSTS = "blob.transport.posts"

    _DEFAULT_PREFIX = "logs"

    _DEFAULT_MODE = "append"

    _DEFAULT_ROLL = "hour"

    _DEFAULT_BATCH_SIZE = 200

    _DEFAULT_FLUSH_INTERVAL = 5.0

    _DEFAULT_MAX_BUFFER = 10_000

    _THREAD_NAME = "blob-transport"

    def __init__(
        self,
        *,
        container_client: Any,
        prefix: str = _DEFAULT_PREFIX,
        mode: str = _DEFAULT_MODE,
        roll: str = _DEFAULT_ROLL,
        batch_size: int = _DEFAULT_BATCH_SIZE,
        flush_interval: float = _DEFAULT_FLUSH_INTERVAL,
        max_buffer: int = _DEFAULT_MAX_BUFFER,
    ) -> None:
        super().__init__(
            counter_prefix="blob",
            batch_size=batch_size,
            flush_interval=flush_interval,
            max_buffer=max_buffer,
        )
        self._container_client = container_client
        self._prefix = prefix.strip("/")
        self._mode = mode.lower()
        self._roll = roll.lower()
        self.batch_size = self._batch_size
        self.flush_interval = flush_interval

        self.setFormatter(JsonLogFormatter())
        self.addFilter(CorrelationFilter())

        self._current_window: str = ""
        self._append_client: Any = None
        self._blob_lock = threading.Lock()

    def _ship(self, batch: list[str]) -> ShipResult:
        if not batch:
            return ShipResult(ok=True, count=0)
        data = "\n".join(batch) + "\n"
        body = data.encode("utf-8")
        Counters.bump_counter(BlobHandler._COUNTER_POSTS)
        try:
            if self._mode == "block":
                self._ship_block(body)
            else:
                self._ship_append(body)
            return ShipResult(ok=True, count=len(batch))
        except Exception:
            return ShipResult(ok=False, count=0)

    def _ship_append(self, body: bytes) -> None:
        client = self._get_append_client()
        client.append_block(body, length=len(body))

    def _get_append_client(self) -> Any:
        window = self._window_key()
        with self._blob_lock:
            if window != self._current_window or self._append_client is None:
                self._current_window = window
                blob_name = self._blob_name_append(window)
                client = self._container_client.get_blob_client(blob_name)
                with contextlib.suppress(Exception):
                    client.create_append_blob()
                self._append_client = client
        return self._append_client

    def _blob_name_append(self, window: str) -> str:
        host = BlobHandler._safe_hostname()
        now = datetime.now(UTC)
        date_path = f"{now.year:04d}/{now.month:02d}/{now.day:02d}"
        return f"{self._prefix}/{date_path}/{host}-{window}.jsonl"

    def _window_key(self) -> str:
        now = datetime.now(UTC)
        if self._roll == "day":
            return f"{now.year:04d}{now.month:02d}{now.day:02d}"
        return f"{now.hour:02d}"

    def _ship_block(self, body: bytes) -> None:
        blob_name = self._blob_name_block()
        client = self._container_client.get_blob_client(blob_name)
        client.upload_blob(body, overwrite=False)

    def _blob_name_block(self) -> str:
        host = BlobHandler._safe_hostname()
        now = datetime.now(UTC)
        ts = now.strftime("%Y%m%d-%H%M%S-%f")[:-3]
        date_path = f"{now.year:04d}/{now.month:02d}/{now.day:02d}"
        return f"{self._prefix}/{date_path}/{host}-{ts}.jsonl"

    @staticmethod
    def make_blob_handler() -> logging.Handler | None:
        container = Failclose.fail_open_env("BLOB_LOG_CONTAINER")
        if not container:
            return None

        account_url = Failclose.fail_open_env("BLOB_LOG_ACCOUNT_URL")
        conn_str = Failclose.fail_open_env("BLOB_LOG_CONNECTION_STRING")
        if not account_url and not conn_str:
            return None

        try:
            container_client = BlobHandler._build_container_client(
                container=container,
                account_url=account_url or None,
                conn_str=conn_str or None,
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "BLOB_LOG_CONTAINER set but the [bloblog] extra (azure-storage-blob) "
                "is not installed — Blob transport disabled.",
            )
            return None
        except Exception:
            logging.getLogger(__name__).debug(
                "Blob transport: failed to build container client — transport disabled.",
                exc_info=True,
            )
            return None

        return BlobHandler(
            container_client=container_client,
            prefix=Failclose.optional_env("BLOB_LOG_PREFIX") or BlobHandler._DEFAULT_PREFIX,
            mode=Failclose.optional_env("BLOB_LOG_MODE") or BlobHandler._DEFAULT_MODE,
            roll=Failclose.optional_env("BLOB_LOG_ROLL") or BlobHandler._DEFAULT_ROLL,
            batch_size=BlobHandler._int_env("BLOB_BATCH_SIZE", BlobHandler._DEFAULT_BATCH_SIZE),
            flush_interval=BlobHandler._float_env(
                "BLOB_FLUSH_INTERVAL", BlobHandler._DEFAULT_FLUSH_INTERVAL
            ),
            max_buffer=BlobHandler._int_env("BLOB_MAX_BUFFER", BlobHandler._DEFAULT_MAX_BUFFER),
        )

    @staticmethod
    def _build_container_client(
        *,
        container: str,
        account_url: str | None,
        conn_str: str | None,
    ) -> Any:
        from azure.storage.blob import ContainerClient  # type: ignore[import-not-found]

        if account_url:
            from vibey.infrastructure.bootstrap.services.identity import Identity

            credential = Identity.build_credential()
            return ContainerClient(
                account_url=account_url, container_name=container, credential=credential
            )

        if conn_str:
            return ContainerClient.from_connection_string(
                conn_str=conn_str, container_name=container
            )

        raise ValueError("Either account_url or conn_str must be provided")

    @staticmethod
    def _safe_hostname() -> str:
        try:
            raw = socket.gethostname() or "host"
        except Exception:
            raw = "host"
        safe = "".join(c if c.isalnum() or c == "-" else "-" for c in raw.lower())
        return safe[:40].strip("-") or "host"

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
