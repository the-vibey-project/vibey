# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.canary_case import CanaryCase


@dataclass(frozen=True)
class BuiltCase:
    """A case made concrete: the file before and after, the diff between them, and -- for a
    defect -- the first and last line of the post-change text the planted text spans."""

    case: CanaryCase
    before: str
    after: str
    diff: str
    lines: tuple[int, int] | None = None
