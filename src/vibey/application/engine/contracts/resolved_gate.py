# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ResolvedGate:
    """One gate a timeout sweep answered with its own default, as the project declared."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    answer: Mapping[str, str]
    waited_seconds: float
