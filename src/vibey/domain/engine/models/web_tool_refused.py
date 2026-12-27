# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.engine.models.vibey_error import VibeyError


class WebToolRefused(VibeyError):
    """The hub will not make this search or fetch: the URL, its host or its address is one it
    never reaches, or the answer is a kind it never reads. Nothing was sent, or nothing more."""

    def __init__(self, message: str, *, hosts: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.hosts = hosts
        """The hosts a fetch had already reached when it was refused (a redirect's, say)."""
        self.audited: bool | None = None
        """Whether the hub wrote this refusal's record; None until it tried."""
