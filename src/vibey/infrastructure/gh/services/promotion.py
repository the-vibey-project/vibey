# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field

from vibey.infrastructure.gh.services.interfaces.promotion_interface import PromotionInterface


@dataclass
class Promotion(PromotionInterface):
    """What happened, in a shape a caller can print or assert on."""

    changed_files: int = 0
    version: str = ""
    bumped: str | None = None  # the derived version, or None when nothing was due
    reason: str = ""  # what the derivation said, verbatim
    released: str | None = None  # the release branch's version, or None when unreadable
    previous: str | None = None  # the version a reused pull request was opened at, if known
    pull_request: int | None = None
    merged: bool = False
    bypassed: bool = False
    notes: list[str] = field(default_factory=list)

    def say(self, note: str) -> None:
        self.notes.append(note)
