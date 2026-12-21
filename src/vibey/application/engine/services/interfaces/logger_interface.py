# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Diagnostics the application emits.

Diagnostics are distinct from the event ledger, which is durable domain history
rather than something an operator can turn down with a flag.  The concrete
notification and telemetry implementations live in ``infrastructure``; the
application only knows these small ports.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LoggerInterface(Protocol):
    """Structured application logging -- implemented by infrastructure/logging."""

    def bind(self, **kwargs: Any) -> LoggerInterface: ...

    def debug(self, event: str, **kwargs: Any) -> None: ...

    def info(self, event: str, **kwargs: Any) -> None: ...

    def warning(self, event: str, **kwargs: Any) -> None: ...

    def error(self, event: str, **kwargs: Any) -> None: ...
