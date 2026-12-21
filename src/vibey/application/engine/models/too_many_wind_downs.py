# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Rotation handoff: handles capacity rejections and wind-downs, producing
no-loss handoff briefs and selecting the next engine.

On wind-down (exit code 75): settle work item as Success (not Failure), build
handoff brief, select next engine. Bound livelock at 3 wind-downs per item.
"""

from vibey.domain.engine.models.vibey_error import VibeyError


class TooManyWindDowns(VibeyError):
    """Raised when a work item has rotated 3+ times due to wind-down."""

    pass
