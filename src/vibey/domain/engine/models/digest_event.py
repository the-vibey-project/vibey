# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DigestEvent:
    kind: str
    """The ledger kind's stored text."""
    at: str
    """When it was produced, ISO-8601."""
    detail: str | None = None
    """A phase the event moved to (`PhaseTransitioned` only): the one payload field read, and
    only when it is a phase this vibey knows."""
