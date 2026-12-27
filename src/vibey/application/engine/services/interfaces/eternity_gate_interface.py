# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The port a worker asks before it claims: may a lane start now (ETERNITY, #1178)?"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.eternity_hold import EternityHold


@runtime_checkable
class EternityGateInterface(Protocol):
    """Infrastructure implements it; the worker only asks. A held lane claims nothing, so
    jobs wait where the queue put them and no worker sleeps on a lease."""

    def admit(self) -> EternityHold | None:
        """None when the host's one lane is now held by the caller, else why not."""
        ...

    def release(self, *, worked: bool) -> None:
        """Gives the lane back; `worked` says a job ran, which earns the rest."""
        ...
