# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonForgeInventory` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class JsonForgeInventoryInterface(Protocol):
    @property
    def sha256(self) -> str: ...

    def classes(self, forge: str) -> tuple[str, ...] | None: ...

    def verified(self, forge: str) -> bool: ...
