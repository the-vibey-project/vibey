# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_BufferedShipper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable


@runtime_checkable
class BufferedShipperInterface(Protocol):
    def emit(self, record: logging.LogRecord) -> None:
        """Format *record* and append it to the in-memory buffer."""
        ...

    def flush(self) -> None:
        """Synchronously drain and ship everything currently in the buffer."""
        ...

    def close(self) -> None:
        """Stop the background thread, drain remaining records, and clean up."""
        ...
