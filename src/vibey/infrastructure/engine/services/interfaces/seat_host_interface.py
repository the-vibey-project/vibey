# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seat host seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.loop import Loop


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
