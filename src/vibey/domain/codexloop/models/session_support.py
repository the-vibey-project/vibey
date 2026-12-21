# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.codexloop.models.explicit import Explicit
from vibey.domain.codexloop.models.most_recent import MostRecent
from vibey.domain.codexloop.models.plan_file import PlanFile


class SessionSupport:
    """Thread identity and how a run selects a session."""

    SessionSelector = PlanFile | MostRecent | Explicit
