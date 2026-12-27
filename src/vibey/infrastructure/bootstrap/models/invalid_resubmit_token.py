# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.services.invalid_action_token import InvalidActionToken


class InvalidResubmitToken(InvalidActionToken):
    """Resubmit token is invalid (alias of ``InvalidActionToken``)."""
