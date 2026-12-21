# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.file_change import FileChange
from vibey.infrastructure.gh.models.git_error import GitError
from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_map_error import ImpactMapError
from vibey.infrastructure.gh.services.interfaces.impact_map_store_interface import (
    ImpactMapStoreInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_planner_interface import (
    ImpactPlannerInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_selector_interface import (
    ImpactSelectorInterface,
)
from vibey.infrastructure.gh.services.interfaces.repo_view_interface import RepoViewInterface
from vibey.infrastructure.gh.services.selection import Selection


class ImpactPlanner(ImpactPlannerInterface):
    """Implements `ImpactPlannerInterface`: loads the map and the diff, and never raises."""

    def __init__(
        self,
        *,
        root: Path,
        config: ImpactConfig,
        view: RepoViewInterface,
        store: ImpactMapStoreInterface,
        selector: ImpactSelectorInterface,
    ) -> None:
        self._root = root
        self._config = config
        self._view = view
        self._store = store
        self._selector = selector

    def plan(
        self, *, base: str, only: Sequence[str] | None = None, always: bool = True
    ) -> Selection:
        try:
            impact = self._store.load(self._root / self._config.map_path)
        except ImpactMapError as exc:
            fallback: Selection = self._selector.full(str(exc), base=base)
            return fallback
        try:
            changes = self._changes(base, only)
        except GitError as exc:
            unsupported: Selection = self._selector.full(str(exc), base=base)
            return unsupported
        selected: Selection = self._selector.select(changes, impact, base=base, always=always)
        return selected

    def _changes(self, base: str, only: Sequence[str] | None) -> list[FileChange]:
        found = {change.path: change for change in self._view.changes(base)}
        if only is None:
            return list(found.values())
        wanted = sorted({self._view.relative(path) for path in only})
        return [
            found.get(path) or FileChange(path, "M" if self._view.exists(path) else "D")
            for path in wanted
        ]
