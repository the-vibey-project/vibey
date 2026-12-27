# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubSettingsLoader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.hub_settings import HubSettings


@runtime_checkable
class HubSettingsLoaderInterface(Protocol):
    def load(self, path: Path) -> HubSettings: ...

    def load_trusted(self, user: Path, project: Path) -> HubSettings:
        """`[hub]` as the person grants it, narrowed by a project's (SP-ACP Task 11a)."""
        ...

    def from_table(self, table: dict[str, Any]) -> HubSettings: ...
