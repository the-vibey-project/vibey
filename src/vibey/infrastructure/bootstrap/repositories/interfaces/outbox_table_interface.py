# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OutboxTable` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class OutboxTableInterface(Protocol):
    def build(self, name: str = ..., *, tracked: bool = ..., metadata: Any = ...) -> Any:
        """The outbox relation as a SQLAlchemy Core `Table`, in the shape of `Outbox.OUTBOX_DDL`."""
        ...
