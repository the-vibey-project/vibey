# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.cap_request import CapRequest
    from vibey.domain.engine.models.cap_field import CapField
    from vibey.domain.engine.services.interfaces.cap_change_interface import CapChangeInterface
    from vibey.domain.engine.services.interfaces.cycle_caps_interface import CycleCapsInterface


@runtime_checkable
class CapChangePlannerInterface(Protocol):
    """Refuses what is not a cap, and says what a request changes."""

    def setting(self, *, max_dollars: object = ..., max_turns: object = ...) -> CapRequest:
        """Raises `InvalidBudgetChange` for a value that is not a cap, or for neither."""
        ...

    def clearing(self, caps: Iterable[CapField]) -> CapRequest:
        """Raises `InvalidBudgetChange` when no cap is named."""
        ...

    def plan(
        self, current: CycleCapsInterface, request: CapRequest
    ) -> tuple[CapChangeInterface, ...]:
        """Dollars first; a cap the request would leave as it is is not a change."""
        ...

    def actor(self, label: str | None, *, account: str) -> str:
        """The label a caller named itself by, checked, or else the account."""
        ...
