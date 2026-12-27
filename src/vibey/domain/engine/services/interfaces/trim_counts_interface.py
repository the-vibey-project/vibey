# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class TrimCountsInterface(Protocol):
    """What the policy removed from inside published records."""

    fields: int

    paths: int

    emails: int

    credentials: int

    @property
    def total(self) -> int:
        """All four, summed."""
        ...

    def plus(self, other: TrimCountsInterface) -> TrimCountsInterface:
        """The two counts added field by field."""
        ...
