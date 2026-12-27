# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Circuit` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.engine_failure_policy_interface import (
        EngineFailurePolicyInterface,
    )


@runtime_checkable
class CircuitInterface(Protocol):
    @staticmethod
    def schedule_probe(capacity: Any, *, now: datetime, attempt: int) -> Any | None:
        """The type system carries the rule: CreditsExhausted can only ever produce a BackoffProbe, never a DeadlineProbe -- because there is no deadline."""
        ...

    @classmethod
    def engine_failure_policy(cls) -> EngineFailurePolicyInterface: ...
