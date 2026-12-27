# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Realign` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.reconcile_interface import (
        ReconcileInterface,
    )


@runtime_checkable
class RealignInterface(Protocol):
    @classmethod
    def realign(
        cls, cfg: GhConfig | None = ..., *, reconciler: type[ReconcileInterface] | None = ...
    ) -> tuple[bool, str]:
        """(changed, message). Raises nothing; the caller decides whether a refusal is fatal."""
        ...
