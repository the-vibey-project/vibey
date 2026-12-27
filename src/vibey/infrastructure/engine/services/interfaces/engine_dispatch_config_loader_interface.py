# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class EngineDispatchConfigLoaderInterface(Protocol):
    """`[engines]`'s dispatch keys from a project's stored config, with `VIBEY_ENGINES_*`
    overlaid and nothing else (ADR-0079)."""

    def load(self, stored: Mapping[str, object], environ: Mapping[str, str] = ...) -> Any: ...
