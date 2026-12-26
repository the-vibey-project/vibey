# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for asking whether the managed automation still matches its configuration (#801)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class ManagedAutomationDriftInterface(Protocol):
    """What `vibey-gh check --ci` would report as drift between the managed automation and
    what a configuration renders."""

    def problems(self, cfg: GhConfig) -> tuple[str, ...]:
        """The drift, empty when they match. May raise `OSError` or `ValueError` when it
        cannot compare."""
        ...
