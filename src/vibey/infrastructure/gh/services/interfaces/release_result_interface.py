# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ReleaseResult` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class ReleaseResultInterface(Protocol):
    @staticmethod
    def publish(
        cfg: GhConfig,
        *,
        target: str,
        version: str | None = ...,
        forge: ForgeAdapterInterface | None = ...,
    ) -> ReleaseResultInterface:
        """Create, but never move or delete, the version tag and its release."""
        ...
