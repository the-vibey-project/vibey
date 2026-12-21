# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SqlHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable


@runtime_checkable
class SqlHandlerInterface(Protocol):
    def ensure_table(self) -> None: ...

    def emit(self, record: logging.LogRecord) -> None: ...

    @staticmethod
    def make_sql_handler() -> logging.Handler | None: ...
