# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Search` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SearchInterface(Protocol):
    @staticmethod
    def display_url(url: str) -> str:
        """`url` as it may be shown: scheme, host, port and path, never its credentials, query or fragment. Never raises: an unreadable port is left out."""
        ...
