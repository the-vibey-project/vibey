# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgeredDispatchOutboxWriter` offers: the outbox writer seam, unchanged; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)


@runtime_checkable
class LedgeredDispatchOutboxWriterInterface(DispatchOutboxWriterInterface, Protocol):
    """A dispatch writer whose every new row is also a ledger event."""
