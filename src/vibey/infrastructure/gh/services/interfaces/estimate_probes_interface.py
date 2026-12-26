# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path

    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
        MaterialProbeInterface,
    )


@runtime_checkable
class EstimateProbesInterface(Protocol):
    """The probes an estimate runs, built from the configuration without reading anything. A
    configuration a probe cannot be built from is a `ValueError` naming what is wrong."""

    def build(
        self, cfg: GhConfig, *, stage_names: Sequence[str], journal: Path | None
    ) -> tuple[MaterialProbeInterface, ...]: ...
