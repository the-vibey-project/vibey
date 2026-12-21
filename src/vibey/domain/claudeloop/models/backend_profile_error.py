# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.autoclaude_error import AutoclaudeError


class BackendProfileError(AutoclaudeError, ValueError):
    """Raised when a ``[profiles.<name>]`` backend profile is invalid or cannot be
    used as asked (unknown name, missing model tier, a ``claude-*`` id sent to a
    local backend, a tool the backend cannot serve).

    A ``ValueError`` as well, so every CLI path that already turns a bad value
    into a usage error (exit 2) handles it without a new except clause.
    """
