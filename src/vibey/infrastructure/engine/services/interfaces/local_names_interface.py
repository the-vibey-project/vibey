# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalNamesInterface(Protocol):
    """The names a LAN device may send in `Host` to reach this computer."""

    def names(self, bound: str) -> frozenset[str]:
        """This computer's host name, its `.local` name, its addresses, and `bound`."""
        ...
