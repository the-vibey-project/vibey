# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import timedelta

from vibey.domain.claudeloop.models.budget import Budget


class Runner:
    """AutonomousRunner — executes domain.loop's pure Decisions against real ports.

    Contains NO capacity or completion logic of its own. Every "is this waitable",
    "how long do we wait", "is the task done" question is answered by domain/ before
    this class ever sees it; this class only performs the I/O domain/loop.py decided
    was needed and feeds the result back in."""

    _DEFAULT_BUDGET = Budget()

    _SLEEP_CHUNK = timedelta(seconds=5)
