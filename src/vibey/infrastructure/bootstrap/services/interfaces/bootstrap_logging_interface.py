# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BootstrapLogging` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable


@runtime_checkable
class BootstrapLoggingInterface(Protocol):
    @staticmethod
    def ensure_bootstrap_logging() -> None:
        """Ensure bootstrap logging is configured."""
        ...

    @staticmethod
    def get_bootstrap_logger(name: str) -> logging.Logger:
        """Get a logger that works during bootstrap phase."""
        ...
