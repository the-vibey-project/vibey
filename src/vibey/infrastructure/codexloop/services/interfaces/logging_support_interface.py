# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoggingSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.log_plan import LogPlan


@runtime_checkable
class LoggingSupportInterface(Protocol):
    @staticmethod
    def configure_logging(
        *, level: str = ..., json_logs: bool = ..., log_file: Path | None = ...
    ) -> None:
        """Install a human console handler, optional JSON console, and optional file."""
        ...

    @staticmethod
    def get_logger(**initial_context: Any) -> Any: ...

    @staticmethod
    def apply_third_party_level(plan: LogPlan) -> None:
        """Raise third-party loggers' floor unless -vv asked for them."""
        ...
