# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase 3 collaborators: automated review and artifact writing."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.severity import Severity


@dataclass(frozen=True, slots=True)
class AutomatedFinding:
    category: str
    text: str
    severity: Severity = Severity.MEDIUM
    ambiguity: Ambiguity = Ambiguity.CLEAR
    finding_id: str | None = None
