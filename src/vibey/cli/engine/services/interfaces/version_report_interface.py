# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the one-line version report `vibey --version` and `vibey -v` print."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class VersionReportInterface(Protocol):
    """Says which engine is installed."""

    def lines(self) -> tuple[str]:
        """`vibey-engine <version>`."""
        ...
