# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class EngineEvent:
    """One line of a runner's events.jsonl, before translation into a
    vibey LedgerEvent -- the adapter's own vocabulary, not ours."""

    kind: str
    at: datetime
    payload: Mapping[str, object]
