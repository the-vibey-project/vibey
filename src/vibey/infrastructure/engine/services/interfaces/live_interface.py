# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_Live` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LiveInterface(Protocol):
    def cancel(self) -> None:
        """Give up: mark the fetch cancelled and shut the live socket, so a read blocked on it returns at once."""
        ...

    def check(self) -> float:
        """The seconds left before the deadline; raises when the caller gave up or none are."""
        ...

    def adopt(self, connection: Any) -> Any:
        """`connection`, held as the live one; or, when the caller gave up while it was being made, closed at once, and the fetch stops."""
        ...

    def bound(self, connection: Any) -> None:
        """Bound the next blocking step on `connection`'s socket by the time left in all."""
        ...
