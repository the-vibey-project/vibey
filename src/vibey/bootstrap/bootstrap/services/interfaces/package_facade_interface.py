# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PackageFacade` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PackageFacadeInterface(Protocol):
    @staticmethod
    def refresh_setting(*names: str, last_repo: Callable[[], Any] | None = None) -> None:
        """Re-read named settings from the cached App Configuration repo and write their values into ``os.environ``."""
        ...
