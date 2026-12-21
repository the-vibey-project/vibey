# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ForgeReview:
    """A review of a change request. `verdict` is the forge-neutral status (e.g., APPROVED,
    CHANGES_REQUESTED).
    """

    id: str
    author: str
    verdict: str
    body: str = ""
