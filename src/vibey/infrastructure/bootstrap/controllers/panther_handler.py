# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import gzip
import json
import logging
from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.panther_handler_interface import (
    PantherHandlerInterface,
)
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.repositories.http_session_factory import HttpSessionFactory
from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
    HttpSessionFactoryInterface,
)
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter


class PantherHandler(_BufferedShipper, PantherHandlerInterface):
    """Buffered handler that ships log events to a Panther SIEM HTTP Log Source."""

    _THREAD_NAME = "panther-transport"

    def __init__(
        self,
        *,
        api_host: str,
        log_source_id: str,
        log_source_token: str,
        batch_size: int = 500,
        max_batch_bytes: int = 1_000_000,
        gzip_threshold: int = 1024,
        flush_interval: float = 5.0,
        max_buffer: int = 10_000,
        timeout: float = 5.0,
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> None:

        super().__init__(
            counter_prefix="panther",
            batch_size=batch_size,
            max_batch_bytes=max_batch_bytes,
            flush_interval=flush_interval,
            max_buffer=max_buffer,
        )
        self._api_host = api_host.rstrip("/")
        self._log_source_id = log_source_id
        self._log_source_token = log_source_token
        self._endpoint = f"{self._api_host}/logsources/{self._log_source_id}/events"
        self.batch_size = self._batch_size
        self.max_batch_bytes = max_batch_bytes
        self.gzip_threshold = max(0, gzip_threshold)
        self.flush_interval = flush_interval
        self.timeout = timeout

        self.setFormatter(JsonLogFormatter())
        self.addFilter(CorrelationFilter())
        self._session: Any = (session_factory or HttpSessionFactory()).create()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            raw = self.format(record)
            try:
                event: dict[str, Any] = json.loads(raw)
            except (ValueError, TypeError):
                event = {"message": raw}
            correlation_id = CorrelationFilter.get_correlation_id()
            if correlation_id and "p_correlation_id" not in event:
                event["p_correlation_id"] = correlation_id
            line = json.dumps(event, default=str)
            maxlen = self._buffer.maxlen or 0
            with self._lock:
                was_full = maxlen > 0 and len(self._buffer) >= maxlen
                self._buffer.append(line)
                current_size = len(self._buffer)
            if was_full:
                Counters.bump_counter("panther.transport.dropped")
            if current_size >= self._batch_size:
                self._flush_now.set()
        except Exception:
            self.handleError(record)

    def _on_close(self) -> None:
        with contextlib.suppress(Exception):
            self._session.close()

    def _ship(self, batch: list[str]) -> ShipResult:
        from vibey.infrastructure.bootstrap.services.panther import Panther

        events: list[dict[str, Any]] = []
        for line in batch:
            try:
                events.append(json.loads(line))
            except (ValueError, TypeError):
                events.append({"message": line})
        if not events:
            return ShipResult(ok=True, count=0)

        payload = json.dumps({"events": events}, default=str).encode("utf-8")
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._log_source_token}",
            "Content-Type": "application/json",
        }
        if len(payload) >= self.gzip_threshold:
            payload = gzip.compress(payload)
            headers["Content-Encoding"] = "gzip"

        Counters.bump_counter(Panther._COUNTER_POSTS)
        try:
            resp = self._session.post(
                self._endpoint, data=payload, headers=headers, timeout=self.timeout
            )
        except Exception:
            return ShipResult(ok=False, count=0)

        status = getattr(resp, "status_code", 0)
        if 200 <= status < 300:
            return ShipResult(ok=True, count=len(events))
        if status == 429:
            Counters.bump_counter(Panther._COUNTER_THROTTLED)
        return ShipResult(ok=False, count=0)
