# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_CountingFileHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging.handlers
from typing import Protocol, runtime_checkable


@runtime_checkable
class CountingFileHandlerInterface(Protocol):
    def emit(self, record: logging.LogRecord) -> None: ...

    def handleError(self, record: logging.LogRecord) -> None: ...

    def flush(self) -> None: ...

    def close(self) -> None: ...

    @staticmethod
    def make_file_handler() -> logging.Handler | None:
        """Build a rotating-file handler from environment configuration."""
        ...
