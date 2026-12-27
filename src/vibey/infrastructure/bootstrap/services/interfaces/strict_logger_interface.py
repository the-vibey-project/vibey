# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_StrictLogger` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable


@runtime_checkable
class StrictLoggerInterface(Protocol):
    @staticmethod
    def env_flag(name: str, default: bool = ...) -> bool: ...

    @staticmethod
    def debug_logging_enabled() -> bool:
        """Second-factor gate on DEBUG output."""
        ...

    @staticmethod
    def effective_log_level() -> int: ...

    def makeRecord(
        self,
        name: str,
        level: int,
        fn: str,
        lno: int,
        msg: object,
        args: object,
        exc_info: object,
        func: str | None = ...,
        extra: dict[str, object] | None = ...,
        sinfo: str | None = ...,
    ) -> logging.LogRecord: ...

    @staticmethod
    def configure_logging(
        *,
        format_string: str = ...,
        silence_defaults: bool = ...,
        extra_noisy_loggers: tuple[str, ...] = ...,
    ) -> None:
        """Install structured-logging defaults. Idempotent — replaces handlers."""
        ...
