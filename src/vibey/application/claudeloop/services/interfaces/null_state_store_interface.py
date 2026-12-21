# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullStateStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class NullStateStoreInterface(Protocol):
    def save(self, run_id: str, state: dict[str, Any]) -> None: ...

    def load(self, run_id: str) -> dict[str, Any] | None: ...
