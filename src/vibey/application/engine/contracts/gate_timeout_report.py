# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.contracts.resolved_gate import ResolvedGate


@dataclass(frozen=True, slots=True)
class GateTimeoutReport:
    """What one gate-timeout sweep found and did.

    ``resolved`` holds every gate answered with its default. ``refused`` names every project
    whose declaration could not be read or honoured, and any read that failed: nothing was
    answered for those (10.g). ``failed`` names every answer that was attempted and failed;
    the gate stays open and the next sweep tries again.
    """

    project_id: UUID | None
    waiting: int = 0
    resolved: tuple[ResolvedGate, ...] = ()
    refused: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
