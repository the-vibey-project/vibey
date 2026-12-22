# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surfaces_config import SurfacesConfig


@runtime_checkable
class SurfacesConfigParserInterface(Protocol):
    """Reads the `[surfaces]` table; `path` names it in any `ConfigError`."""

    def parse(self, table: dict[str, Any], path: str) -> SurfacesConfig: ...
