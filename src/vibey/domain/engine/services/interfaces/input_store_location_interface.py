# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InputStoreLocation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class InputStoreLocationInterface(Protocol):
    def describe(self) -> str:
        """The store in words for doctor and errors: scheme, host, bucket and prefix, or the local folder. Never a credential (none is held here) and never user info (refused)."""
        ...

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> InputStoreLocationInterface:
        """The location an `[inputs]` table's store keys declare, each missing key its default. A key that would do nothing for the chosen store is refused, so a typo cannot hide."""
        ...
