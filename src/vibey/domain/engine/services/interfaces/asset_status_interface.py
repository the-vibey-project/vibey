# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AssetStatus` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AssetStatusInterface(Protocol):
    @property
    def revision(self) -> int:
        """The revision this status is about; `0` before any exists."""
        ...

    @property
    def location(self) -> str:
        """Where a reviewer finds it: its file, or why there is none."""
        ...

    @property
    def settled(self) -> bool: ...

    @property
    def resolved(self) -> bool:
        """Accepted or waived *at the newest revision*: an accepted revision 1 does not cover a revision 2 that exists because someone asked for another."""
        ...

    @property
    def undecided(self) -> bool: ...

    def reason(self) -> str: ...
