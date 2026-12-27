# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SupersededReport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.infrastructure.gh.models.gh_config import GhConfig


@runtime_checkable
class SupersededReportInterface(Protocol):
    @property
    def ok(self) -> bool: ...

    def checklist_markdown(self, version: str) -> str:
        """The list as a Markdown task list; "" when nothing is superseded."""
        ...

    @staticmethod
    def governance_changed(patterns: tuple[str, ...], changed: list[str]) -> bool:
        """Did this release ratify a governance change? fnmatch globs over changed paths."""
        ...

    @staticmethod
    def released_versions(
        index: str, project: str, timeout: int = ..., *, opener: Callable[..., Any] = ...
    ) -> list[str]:
        """Every version the index holds that is not already yanked."""
        ...

    @staticmethod
    def order(version: str) -> tuple[int, ...] | None:
        """A sortable key for `N.N.N` and `N.N.N.devN`, or None if this cannot parse it."""
        ...

    @staticmethod
    def supersede(versions: list[str], current: str, keep: int) -> list[str]:
        """Which versions are superseded: everything below `current`, minus the newest `keep`."""
        ...

    @staticmethod
    def report_superseded(
        cfg: GhConfig,
        index: str,
        project: str,
        current: str,
        changed_files: list[str] | None = ...,
        *,
        opener: Callable[..., Any] = ...,
    ) -> SupersededReportInterface:
        """Work out what `current` supersedes on `index`, honouring `keep`."""
        ...
