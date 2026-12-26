# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Finding` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.git_origin_reader_interface import (
        GitOriginReaderInterface,
    )


@runtime_checkable
class FindingInterface(Protocol):
    @staticmethod
    def diagnose(
        cfg: GhConfig | None = ...,
        root: Path | None = ...,
        *,
        env: Mapping[str, str] | None = ...,
        origin: GitOriginReaderInterface | None = ...,
    ) -> Sequence[FindingInterface]: ...
