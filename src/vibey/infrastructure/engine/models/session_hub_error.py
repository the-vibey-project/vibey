# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Literal

from vibey.domain.engine.models.vibey_error import VibeyError

type SessionHubFailure = Literal[
    "unconfigured", "refused", "ended", "forbidden", "budget", "unreachable", "failed"
]


class SessionHubError(VibeyError):
    """The hub could not be asked, or refused. `kind` says which; the message never carries the
    token."""

    def __init__(self, message: str, *, kind: SessionHubFailure) -> None:
        super().__init__(message)
        self.kind: SessionHubFailure = kind
