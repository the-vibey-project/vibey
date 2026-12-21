# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Logging` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.log_plan import LogPlan


@runtime_checkable
class LoggingInterface(Protocol):
    @staticmethod
    def configure_logging(
        *, log_file: Path | None, level: str = ..., human_console: bool = ...
    ) -> None:
        """Install dual stderr handlers (human + JSON) and optional file handler."""
        ...

    @staticmethod
    def get_logger(**initial_context: Any) -> Any: ...

    @staticmethod
    def apply_third_party_level(plan: LogPlan) -> None:
        """Raise third-party loggers' floor unless -vv asked for them."""
        ...
