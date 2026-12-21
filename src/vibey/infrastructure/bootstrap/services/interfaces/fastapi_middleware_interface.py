# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FastapiMiddleware` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class FastapiMiddlewareInterface(Protocol):
    @staticmethod
    def install_middleware(
        app: Any,
        *,
        probe_paths: Iterable[str] = ...,
        alert_subject_prefix: str = ...,
        fire_alerts: bool = ...,
    ) -> None:
        """Register a single timing/alerting middleware on the FastAPI app."""
        ...
