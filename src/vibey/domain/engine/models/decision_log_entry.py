# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DecisionLogEntry:
    """ADR-shaped: every decision ever recorded, open or superseded."""

    decision_id: str
    title: str
    choice: str
    rationale: str
    alternatives: tuple[str, ...]
    superseded_by: str | None
    seq: int
