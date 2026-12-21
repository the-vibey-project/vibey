# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TidyReport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
        ForgeAdapterInterface,
    )


@runtime_checkable
class TidyReportInterface(Protocol):
    @property
    def deletable(self) -> int: ...

    @property
    def clean(self) -> bool:
        """Cloud-and-clone technical cleanliness, the doctrine's bar."""
        ...

    @staticmethod
    def survey(
        cfg: GhConfig,
        local: bool = ...,
        refresh: bool = ...,
        *,
        forge: ForgeAdapterInterface | None = ...,
    ) -> TidyReportInterface:
        """Enumerate the mess. `local=False` (CI) surveys only the cloud classes — an ephemeral runner's clone has no stashes or worktrees worth judging."""
        ...

    @staticmethod
    def apply(
        cfg: GhConfig,
        report: TidyReportInterface,
        run: Callable[..., subprocess.CompletedProcess[bytes]] = ...,
    ) -> tuple[str, ...]:
        """Delete exactly the provably-lossless classes; return what was done."""
        ...
