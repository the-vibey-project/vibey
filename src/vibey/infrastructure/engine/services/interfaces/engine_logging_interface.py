# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineLogging` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.log_plan import LogPlan


@runtime_checkable
class EngineLoggingInterface(Protocol):
    @staticmethod
    def configure_logging(
        plan: LogPlan, *, log_file: Path | None = ..., human_console: bool = ...
    ) -> None:
        """Install the console handlers and, optionally, a file handler."""
        ...

    @staticmethod
    def apply_third_party_level(plan: LogPlan) -> None:
        """Raise third-party loggers' floor unless -dd asked for them."""
        ...

    @staticmethod
    def get_logger(**initial_context: Any) -> Any: ...
