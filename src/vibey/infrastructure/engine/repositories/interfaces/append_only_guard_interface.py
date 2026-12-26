# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AppendOnlyGuard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AppendOnlyGuardInterface(Protocol):
    def install(self, engine: Any) -> None:
        """Refuse, on `engine`, every UPDATE or DELETE of an append-only table."""
        ...
