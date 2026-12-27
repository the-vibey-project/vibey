# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.actor import Actor


@runtime_checkable
class ActorResolverInterface(Protocol):
    """Resolves a typed actor label to the one reading it names."""

    def resolve(self, label: str) -> Actor:
        """Raises `InvalidLedgerQuery` for a label that names nothing."""
        ...
