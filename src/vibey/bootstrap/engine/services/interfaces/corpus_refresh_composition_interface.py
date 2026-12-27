# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CorpusRefreshComposition` offers; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.corpus_refresher_interface import (
        CorpusRefresherInterface,
    )
    from vibey.bootstrap.engine.models.app_resources import AppResources
    from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
        DiskFitCheckInterface,
    )


@runtime_checkable
class CorpusRefreshCompositionInterface(Protocol):
    def refresher(
        self,
        resources: AppResources,
        *,
        dump: Path,
        dumped_on: date,
        index: str,
        disk: DiskFitCheckInterface,
    ) -> CorpusRefresherInterface: ...
