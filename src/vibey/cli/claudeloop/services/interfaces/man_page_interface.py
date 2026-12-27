# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ManPage` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class ManPageInterface(Protocol):
    @staticmethod
    def render_man_page() -> str:
        """Return a plain-text manual page (suitable for ``man -l -``)."""
        ...

    @staticmethod
    def write_man_page(render: Callable[[], str] | None = ...) -> None: ...
