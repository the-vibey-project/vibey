# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for announcing a red permanent branch (vibey ADR-0016)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BranchHealthVerdict:
    """What one completed CI run says about its branch, and what was done about it.

    `state` is `red`, `green`, `unknown` or `ignored`. Unknown is its own answer, never
    folded into green: a cancelled or half-reported run proves nothing either way, and
    closing the alert on it would announce a recovery nobody observed.
    """

    state: str
    reason: str
    issue: int | None = None
