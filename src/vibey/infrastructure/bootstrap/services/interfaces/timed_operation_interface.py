# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TimedOperation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from contextlib import AbstractContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class TimedOperationInterface(Protocol):
    @staticmethod
    def timed_operation(
        logger: logging.Logger, operation: str, **extra: Any
    ) -> AbstractContextManager[dict[str, Any]]:
        """Time a block; emit a DEBUG log on exit if the logger is enabled for DEBUG."""
        ...
