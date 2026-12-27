# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.queue_config import QueueConfig


@runtime_checkable
class QueueConfigLoaderInterface(Protocol):
    """Reads `[queue]` from a vibey.toml, and only `[queue]`."""

    def load(self, path: Path, *, environ: Mapping[str, str] | None = ...) -> QueueConfig:
        """The declared queue policy. A missing file declares nothing -- the operator
        alone may reorder -- and a malformed one raises rather than being read as
        empty, so a broken declaration is never mistaken for none."""
        ...
