# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.vibey_error import VibeyError


class WebBudgetExhausted(VibeyError):
    """The principal used its `[web]` budget for this hour; the message names the budget."""
