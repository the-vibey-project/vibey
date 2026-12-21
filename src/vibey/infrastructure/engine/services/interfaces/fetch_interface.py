# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Fetch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import http.client
from typing import Protocol, runtime_checkable


@runtime_checkable
class FetchInterface(Protocol):
    @staticmethod
    def pinned_connect(
        scheme: str, host: str, port: int, ip: str, timeout: float
    ) -> http.client.HTTPConnection:
        """A connection to `ip` that still names `host` for the Host header and TLS. An https connection verifies the certificate against `host` with Python's default context."""
        ...

    @staticmethod
    def html_to_text(markup: str) -> tuple[str, str]:
        """`(title, text)` of an HTML document: no scripts, styles or navigation."""
        ...
