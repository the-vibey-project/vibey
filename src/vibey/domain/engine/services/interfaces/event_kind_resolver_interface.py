# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class EventKindResolverInterface(Protocol):
    """Resolves a typed event-kind label, by value or name, any case."""

    def resolve(self, label: str) -> Any:
        """A known member, or -- when the resolver accepts one -- the label as an
        unrecognized kind to match exactly. Raises `InvalidLedgerQuery` otherwise."""
        ...
