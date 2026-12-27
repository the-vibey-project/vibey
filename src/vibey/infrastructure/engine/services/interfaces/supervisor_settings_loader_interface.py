# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Mirrors `vibey/infrastructure/supervisor.py` (ADR-0016). Declares only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.supervisor_settings import SupervisorSettings


@runtime_checkable
class SupervisorSettingsLoaderInterface(Protocol):
    """Reads `[supervisor]`; refuses an unknown key or a mistyped value by name."""

    def load(self, path: Path) -> SupervisorSettings:
        """The table in `path`, or every default when the file does not exist."""
        ...

    def from_mapping(self, section: Mapping[str, object]) -> SupervisorSettings: ...
