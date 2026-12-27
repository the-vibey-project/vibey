# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.interfaces.panther_interface import PantherInterface

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
        HttpSessionFactoryInterface,
    )
    from vibey.infrastructure.bootstrap.services.panther_search_client import PantherSearchClient


class Panther(PantherInterface):
    """Panther SIEM logging transport — buffered, background-thread HTTP shipper."""

    _COUNTER_POSTS = "panther.transport.posts"

    _COUNTER_THROTTLED = "panther.transport.throttled"

    @staticmethod
    def make_panther_handler(
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> logging.Handler | None:
        from vibey.infrastructure.bootstrap.controllers.panther_handler import PantherHandler

        api_host = Failclose.fail_open_env("PANTHER_API_HOST")
        source_id = Failclose.fail_open_env("PANTHER_LOG_SOURCE_ID")
        source_token = Failclose.fail_open_env("PANTHER_LOG_SOURCE_TOKEN")

        if not api_host or not source_id or not source_token:
            return None

        try:
            return PantherHandler(
                api_host=api_host,
                log_source_id=source_id,
                log_source_token=source_token,
                batch_size=Panther._int_env("PANTHER_BATCH_SIZE", 500),
                max_batch_bytes=Panther._int_env("PANTHER_MAX_BATCH_BYTES", 1_000_000),
                gzip_threshold=Panther._int_env("PANTHER_GZIP_THRESHOLD", 1024),
                flush_interval=Panther._float_env("PANTHER_FLUSH_INTERVAL", 5.0),
                max_buffer=Panther._int_env("PANTHER_MAX_BUFFER", 10_000),
                timeout=Panther._float_env("PANTHER_TIMEOUT", 5.0),
                session_factory=session_factory,
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "Panther env vars are set but the [panther] extra (requests) is not "
                "installed — Panther transport disabled.",
            )
            return None

    @staticmethod
    def make_panther_search_client(
        session_factory: HttpSessionFactoryInterface | None = None,
    ) -> PantherSearchClient | None:
        from vibey.infrastructure.bootstrap.services.panther_search_client import (
            PantherSearchClient,
        )

        api_host = Failclose.fail_open_env("PANTHER_API_HOST")
        api_key = Failclose.fail_open_env("PANTHER_API_KEY")

        if not api_host or not api_key:
            return None

        try:
            return PantherSearchClient(
                api_host=api_host,
                api_key=api_key,
                timeout=Panther._float_env("PANTHER_TIMEOUT", 10.0),
                session_factory=session_factory,
            )
        except ImportError:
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
