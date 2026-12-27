# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocationResolver` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
        ResolvedLocationInterface,
    )


@runtime_checkable
class LocationResolverInterface(Protocol):
    def resolve(self, *, refresh: bool = ...) -> ResolvedLocationInterface | None:
        """The first source that answers, or None when none does. An override is never cached: it is read fresh, so editing it takes effect on the next beat."""
        ...
