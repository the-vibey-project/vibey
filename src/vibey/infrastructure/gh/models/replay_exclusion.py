# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Something a replay does not restore, and why (#1575)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayExclusion:
    subject: str
    reason: str
