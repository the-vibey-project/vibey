# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seat host seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from uuid import UUID

    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.models.run_control_command import RunControlCommand


@runtime_checkable
class SeatHostInterface(Protocol):
    """One model's consumer of its seat queue (ADR-0046 §3)."""

    @property
    def loop_id(self) -> Loop:
        """The loop this host serves."""
        ...

    @property
    def seat(self) -> str:
        """The seat slug."""
        ...

    @property
    def model(self) -> str | None:
        """The model the seat carries; None for a paid seat."""
        ...

    @property
    def consuming(self) -> bool:
        """Whether the seat queue has this host's consumer."""
        ...

    async def declare(self) -> None:
        """Declare the seat queue and its dead queue."""
        ...

    async def consume(self) -> None:
        """Consume exclusively; raise LoopInstanceRefused when another instance does."""
        ...

    async def cancel(self) -> None:
        """Stop consuming."""
        ...

    async def start(self) -> None:
        """Declare, then consume."""
        ...

    @property
    def busy(self) -> bool:
        """Whether any run is registered."""
        ...

    def active_run_ids(self) -> tuple[UUID, ...]:
        """The registered run ids, in start order."""
        ...

    def control(self, run_id: UUID, command: RunControlCommand, text: str | None) -> bool:
        """Deliver a command to a run; False when this host is not running it."""
        ...

    def stop_lower_attempts(self, key: str, attempt: int) -> tuple[UUID, ...]:
        """Stop every run of `key` below `attempt`; return their ids."""
        ...

    def set_on_run_finished(self, callback: Callable[[str], Awaitable[None]] | None) -> None:
        """Await `callback(seat)` after every run this host started has ended."""
        ...

    async def stop(self, grace_seconds: float) -> None:
        """Drain: stop consuming, wait, then abandon what is still running."""
        ...
