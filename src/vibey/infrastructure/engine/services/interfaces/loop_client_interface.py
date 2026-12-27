# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The caller's side of the loop bus. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import timedelta

    from vibey.domain.engine.contracts.run_request import RunRequest
    from vibey.domain.engine.models.loop import Loop
    from vibey.domain.engine.models.run_accepted import RunAccepted
    from vibey.domain.engine.models.run_control import RunControl
    from vibey.domain.engine.models.run_progress import RunProgress
    from vibey.domain.engine.models.run_result import RunResult


@runtime_checkable
class LoopClientInterface(LoopRoutingPortInterface, Protocol):
    """Routes a job and submits a run over the bus (ADR-0046 §3)."""

    async def start(self) -> None:
        """Open the private reply queue; a second call does nothing."""
        ...

    async def stop(self) -> None:
        """Stop consuming replies and release every waiting caller."""
        ...

    async def submit_and_wait(
        self,
        request: RunRequest,
        *,
        accept_wait: timedelta,
        run_wait: timedelta,
        on_progress: Callable[[RunProgress], None] | None = ...,
        on_accepted: Callable[[RunAccepted], None] | None = ...,
    ) -> RunResult:
        """Submit `request`, forward its progress and return its terminal result."""
        ...

    async def submit(self, request: RunRequest) -> str:
        """Submit `request` without asking for any reply; returns its message id."""
        ...

    async def publish_control(self, loop_id: Loop, control: RunControl) -> None:
        """Send a command about a run to its loop; nothing replies."""
        ...
