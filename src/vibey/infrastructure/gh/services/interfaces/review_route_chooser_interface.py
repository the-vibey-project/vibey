# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.review_transport_interface import (
        ReviewTransportInterface,
    )


@runtime_checkable
class ReviewRouteChooserInterface(Protocol):
    """Which route a review or triage takes to its model (sub-doctrine 8.c)."""

    def choose(
        self,
        *,
        route: str,
        loop_command: Sequence[str],
        base_url: str,
        model: str,
        opener: Callable[..., Any] | None = ...,
    ) -> tuple[ReviewTransportInterface, str]:
        """The transport and the words that name it on the verdict. Raises `ReviewRefused`
        when `route` demands the loop and nothing on it can answer."""
        ...
