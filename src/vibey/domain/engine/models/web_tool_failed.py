# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.vibey_error import VibeyError


class WebToolFailed(VibeyError):
    """The search backends, or the page, did not answer. The message names no query and no URL."""

    def __init__(
        self, message: str, *, tried: tuple[str, ...] = (), hosts: tuple[str, ...] = ()
    ) -> None:
        super().__init__(message)
        self.tried = tried
        """The backends asked before it failed: a query that reached Brave left the computer."""
        self.hosts = hosts
        """The hosts a fetch reached before it failed."""
        self.audited: bool | None = None
        """Whether the hub wrote this failure's record; None until it tried."""
