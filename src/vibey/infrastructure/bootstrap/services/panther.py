# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.bootstrap.services.failclose import Failclose
from vibey.infrastructure.bootstrap.services.interfaces.panther_interface import PantherInterface

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.panther_search_client import PantherSearchClient


class Panther(PantherInterface):
    """Panther SIEM logging transport — buffered, background-thread HTTP shipper."""

    _COUNTER_POSTS = "panther.transport.posts"

    _COUNTER_THROTTLED = "panther.transport.throttled"

    @staticmethod
    def _build_session() -> Any:
        import requests  # type: ignore[import-untyped]
        from requests.adapters import HTTPAdapter  # type: ignore[import-untyped]
        from urllib3.util.retry import Retry

        retry = Retry(
            total=5,
            backoff_factor=1.0,
            backoff_jitter=0.3,
            status_forcelist=(408, 429, 500, 502, 503, 504),
            allowed_methods=frozenset(["POST"]),
            respect_retry_after_header=True,
            raise_on_status=False,
        )
        session = requests.Session()
        adapter = HTTPAdapter(max_retries=retry, pool_connections=2, pool_maxsize=4)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    @staticmethod
    def make_panther_handler() -> logging.Handler | None:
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
            )
        except ImportError:
            logging.getLogger(__name__).debug(
                "Panther env vars are set but the [panther] extra (requests) is not "
                "installed — Panther transport disabled.",
            )
            return None

    @staticmethod
    def make_panther_search_client() -> PantherSearchClient | None:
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
