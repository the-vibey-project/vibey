# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for the nightly full CI run's watermark and its tracking issue (vibey ADR-0016).

`vibey.infrastructure.gh.services.ci_nightly` supplies the class. The verdict is declared beside the port, as
`BranchHealthVerdict` is, so a test double needs nothing from the implementation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NightlyVerdict:
    """What one nightly run's report did: `red`, `green` or `unknown`, why, and the issue."""

    state: str
    reason: str
    issue: int | None = None
