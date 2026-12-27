# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StateKeyStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class StateKeyStoreInterface(Protocol):
    def where(self) -> str:
        """Where the key in use was found, or "" when there is none."""
        ...

    def text(self) -> str: ...

    def load(self) -> bytes: ...

    def create(self) -> str:
        """Make a key and keep it; refuses while one exists. Where it was kept."""
        ...
