# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ConfigRefresh` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable


@runtime_checkable
class ConfigRefreshInterface(Protocol):
    @staticmethod
    def refresh_log_flags(settings: Iterable[str] = ..., facade: object | None = None) -> None:
        """Re-read named settings from App Config, then reapply logging if the effective level changed. Best-effort end-to-end."""
        ...
