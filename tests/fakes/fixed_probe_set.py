# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A probe composition that hands back the probes it was given (#802)."""

from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)


class FixedProbeSet:
    """Implements `EstimateProbesInterface`: the same probes every time, or `error` raised,
    with every build kept as `(cfg, stage names, journal)`."""

    def __init__(self, *probes: MaterialProbeInterface, error: Exception | None = None) -> None:
        self.probes = probes
        self.error = error
        self.calls: list[tuple[GhConfig, tuple[str, ...], Path | None]] = []

    def build(
        self, cfg: GhConfig, *, stage_names: Sequence[str], journal: Path | None
    ) -> tuple[MaterialProbeInterface, ...]:
        self.calls.append((cfg, tuple(stage_names), journal))
        if self.error is not None:
            raise self.error
        return self.probes
