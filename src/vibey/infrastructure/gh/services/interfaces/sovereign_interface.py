# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Sovereign` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.infrastructure.gh.models.readiness import Readiness
    from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
        LaneReadinessInterface,
    )


@runtime_checkable
class SovereignInterface(Protocol):
    @staticmethod
    def beat(
        ref: str,
        *,
        readiness: LaneReadinessInterface,
        remote: str = ...,
        cwd: str | None = ...,
        run: Callable[..., tuple[int, str]] | None = ...,
    ) -> Readiness:
        """`SovereignHeartbeat(...).beat(readiness)`: publish only through the gate of the repository at `cwd`, and only when the lane can serve."""
        ...

    @staticmethod
    def probe(
        ref: str,
        *,
        max_age_minutes: int,
        remote: str = ...,
        cwd: str | None = ...,
        now: float | None = ...,
        run: Callable[..., tuple[int, str]] | None = ...,
    ) -> Readiness:
        """`SovereignHeartbeat(...).probe(...)`: whether the lane may be scheduled now."""
        ...
