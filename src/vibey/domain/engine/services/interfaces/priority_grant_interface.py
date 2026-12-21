# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.caller import Caller
    from vibey.domain.engine.models.priority_decision import PriorityDecision


@runtime_checkable
class PriorityGrantInterface(Protocol):
    """Who may reorder a project's queue: the account owning its reviewed
    configuration, and the sources that configuration declares, run by that account."""

    @property
    def declared(self) -> frozenset[str]: ...

    @property
    def anchor(self) -> str:
        """The reviewed configuration whose owner is the operator, as a path."""
        ...

    def decide(self, source: str | None, caller: Caller) -> PriorityDecision:
        """No source: admitted only when `caller` owns the anchor. A source: admitted
        only when declared AND `caller` owns the anchor."""
        ...
