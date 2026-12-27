# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AutomationState:
    lineage_sha: str
    current_sha: str
    attempts: int = 0
    review_sha: str | None = None
    review_passed: bool | None = None
    # False when the recorded review failed ONLY in the half the sovereign lane carried.
    # A local model's finding never triggers automated repair, so such a head is reviewed
    # again rather than repaired. None -- every review recorded before the lanes split,
    # and every review the paid lane answered alone -- keeps the old reading.
    review_repairable: bool | None = None
    # Reviews of `review_incomplete_sha` whose answer was not a verdict (no finding behind a
    # failure, or a placeholder summary). They are retried, never judged, and bounded by the
    # same attempt budget as repairs; the count belongs to one head and resets on a new one.
    review_incomplete: int = 0
    review_incomplete_sha: str | None = None
    replacement_pr: int | None = None
    heals: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)
