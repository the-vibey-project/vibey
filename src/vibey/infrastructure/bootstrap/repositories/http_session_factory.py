# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production session factory: a `requests.Session` that retries what is worth retrying."""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.repositories.interfaces.http_session_factory_interface import (
    HttpSessionFactoryInterface,
)


class HttpSessionFactory(HttpSessionFactoryInterface):
    def create(self) -> Any:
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
