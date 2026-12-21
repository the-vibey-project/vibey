# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopCapabilitiesService` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.prepared_capabilities import PreparedCapabilities
    from vibey.application.engine.contracts.prune_report import PruneReport
    from vibey.application.engine.contracts.run_web_access import RunWebAccess


@runtime_checkable
class LoopCapabilitiesServiceInterface(Protocol):
    def prepare(
        self, *, project_config: Path | None, folders: Sequence[Path]
    ) -> PreparedCapabilities: ...

    def grant_web(
        self, prepared: PreparedCapabilities, web: RunWebAccess
    ) -> PreparedCapabilities: ...

    def release(self, prepared: PreparedCapabilities) -> None: ...

    def sweep(self) -> PruneReport: ...
