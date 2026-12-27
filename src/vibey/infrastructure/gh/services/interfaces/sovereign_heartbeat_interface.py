# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.readiness import Readiness
    from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
        LaneReadinessInterface,
    )


@runtime_checkable
class SovereignHeartbeatInterface(Protocol):
    """Publishes the heartbeat through a gate when the lane can serve, and reads its age."""

    def beat(self, readiness: LaneReadinessInterface) -> Readiness:
        """Publish only from a repository with a pre-push gate, and only when `readiness`
        says the lane can serve; otherwise push nothing and say why. Never raises: every
        failure, a readiness that raises included, comes back as a reason."""
        ...

    def probe(self, *, max_age_minutes: int, now: float | None = ...) -> Readiness:
        """Whether a heartbeat younger than `max_age_minutes` is on the remote."""
        ...
