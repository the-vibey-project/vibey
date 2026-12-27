# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cap_field import CapField


@runtime_checkable
class CapChangeInterface(Protocol):
    """One cap, from the value it had to the value it has now."""

    field: CapField

    old: float | int | None

    new: float | int | None

    def payload(self, *, by: str, account: str) -> dict[str, object]:
        """The `BudgetCapChanged` event's payload: `field`, `old`, `new`, `by`, `account`."""
        ...
