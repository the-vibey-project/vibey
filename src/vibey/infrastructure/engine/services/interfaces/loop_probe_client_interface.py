# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The probe side of the loop client. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import timedelta

    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.models.run_result import RunResult


@runtime_checkable
class LoopProbeClientInterface(Protocol):
    """Asks a loop a question on its probe queue (ADR-0046 §4)."""

    async def start(self) -> None:
        """Open the private reply queue; a second call does nothing."""
        ...

    async def stop(self) -> None:
        """Stop consuming replies."""
        ...

    async def probe(
        self,
        loop_id: Loop,
        args: tuple[str, ...],
        *,
        cwd: str,
        timeout: timedelta,
        engine_id: str | None = ...,
    ) -> RunResult | None:
        """The loop's answer, or None when nothing answered within `timeout`."""
        ...
