# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class IssueState:
    """What the automation already did to this issue, stored on the issue itself."""

    issue: int
    fingerprint: str
    attempts: int = 0
    branch: str | None = None
    pull_request: int | None = None
    history: list[dict[str, Any]] = field(default_factory=list)
