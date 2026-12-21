# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.explicit_session_selector import ExplicitSessionSelector
from vibey.domain.claudeloop.models.most_recent_session_selector import MostRecentSessionSelector
from vibey.domain.claudeloop.models.plan_file_selector import PlanFileSelector


class Session:
    """Session reference and selection value objects."""

    SessionSelector = PlanFileSelector | ExplicitSessionSelector | MostRecentSessionSelector
