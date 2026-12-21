# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RepositoryProfileConfig` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RepositoryProfileConfigInterface(Protocol):
    def settings(self) -> dict[str, bool | str]:
        """Every setting this table manages, as the workflow sends it and the audit reads it."""
        ...
