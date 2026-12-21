# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PushVerdict:
    """Whether a push carries code, and why. Satisfies `PushVerdictInterface` by shape:
    a frozen dataclass cannot inherit the protocol's read-only properties."""

    carries_code: bool
    reason: str
