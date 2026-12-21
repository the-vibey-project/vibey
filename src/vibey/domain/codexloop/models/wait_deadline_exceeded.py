# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.codexloop.models.codexloop_error import CodexloopError


class WaitDeadlineExceeded(CodexloopError):
    """Wait / probe loop hit the configured max-wait deadline."""
