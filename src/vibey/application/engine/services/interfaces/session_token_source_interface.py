# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SessionTokenSourceInterface(Protocol):
    """Where a session's token comes from: random in production, fixed in tests."""

    def token(self) -> str:
        """A fresh, unguessable token: printable ASCII with no whitespace."""
        ...
