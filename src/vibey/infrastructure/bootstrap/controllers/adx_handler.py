# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Azure Data Explorer (Kusto) logging transport — streaming NDJSON ingest."""

from __future__ import annotations

import io
import logging
from typing import Any

from vibey.infrastructure.bootstrap.controllers.interfaces.adx_handler_interface import (
    AdxHandlerInterface,
)
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter


class AdxHandler(_BufferedShipper, AdxHandlerInterface):
    """Buffered handler streaming NDJSON to ADX via streaming ingestion."""

    _COUNTER_FLUSHES = "adx.transport.flushes"

    _THREAD_NAME = "adx-transport"

    def __init__(
        self,
        *,
        cluster_uri: str,
        database: str,
        table: str = "Logs",
        credential: Any = None,
        batch_size: int = 200,
        flush_interval: float = 5.0,
        max_buffer: int = 10_000,
    ) -> None:
        super().__init__(
            counter_prefix="adx",
            batch_size=batch_size,
            flush_interval=flush_interval,
            max_buffer=max_buffer,
        )
        self._cluster_uri = cluster_uri
        self._database = database
        self._table = table
        self._credential = credential
        self._client: Any = None

        self.setFormatter(JsonLogFormatter())
        self.addFilter(CorrelationFilter())

    def _get_client(self) -> Any:
        if self._client is None:
            from azure.kusto.data import KustoConnectionStringBuilder
            from azure.kusto.ingest import KustoStreamingIngestClient

            if self._credential is not None:
                kcsb = KustoConnectionStringBuilder.with_azure_token_credential(
                    self._cluster_uri, self._credential
                )
            else:
                from vibey.infrastructure.bootstrap.services.identity import Identity

                kcsb = KustoConnectionStringBuilder.with_azure_token_credential(
                    self._cluster_uri, Identity.build_credential()
                )
            self._client = KustoStreamingIngestClient(kcsb)
        return self._client

    def _ship(self, batch: list[str]) -> ShipResult:
        if not batch:
            return ShipResult(ok=True, count=0)
        Counters.bump_counter(AdxHandler._COUNTER_FLUSHES)
        try:
            from azure.kusto.data.data_format import DataFormat
            from azure.kusto.ingest import IngestionProperties

            payload = "\n".join(batch)
            props = IngestionProperties(
                database=self._database,
                table=self._table,
                data_format=DataFormat.MULTIJSON,
            )
            self._get_client().ingest_from_stream(io.StringIO(payload), ingestion_properties=props)
            return ShipResult(ok=True, count=len(batch))
        except Exception:
            return ShipResult(ok=False, count=0)

    @staticmethod
    def make_adx_handler() -> logging.Handler | None:
        cluster_uri = Failclose.fail_open_env("ADX_CLUSTER_URI")
        database = Failclose.fail_open_env("ADX_DATABASE")
        if not cluster_uri or not database:
            return None
        table = Failclose.optional_env("ADX_TABLE") or "Logs"
        try:
            return AdxHandler(
                cluster_uri=cluster_uri,
                database=database,
                table=table,
                batch_size=AdxHandler._int_env("ADX_BATCH_SIZE", 200),
                flush_interval=AdxHandler._float_env("ADX_FLUSH_INTERVAL", 5.0),
                max_buffer=AdxHandler._int_env("ADX_MAX_BUFFER", 10_000),
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "ADX env set but [adxlog] extra not installed — ADX transport disabled."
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
