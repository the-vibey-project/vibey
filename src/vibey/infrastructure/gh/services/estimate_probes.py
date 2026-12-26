# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The probes `vibey-gh estimate` runs, built from `[estimate]` (#802, #134).

One place names every probe the command runs, in the order they run, so the handler never
changes when a probe is added and a test can state exactly which probes run. Building a
probe reads nothing: every probe looks only when the estimate asks it to measure. A
configuration a probe cannot be built from is a `ValueError` naming what is wrong, which
the command reports as a usage error.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.repositories.fit_journal import FitJournal
from vibey.infrastructure.gh.services.agency_probe import AgencyProbe
from vibey.infrastructure.gh.services.hardware_series import HardwareSeries
from vibey.infrastructure.gh.services.interfaces.estimate_probes_interface import (
    EstimateProbesInterface,
)
from vibey.infrastructure.gh.services.network_probe import NetworkProbe
from vibey.infrastructure.gh.services.software_probe import SoftwareProbe

if TYPE_CHECKING:
    from pathlib import Path

    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
        MaterialProbeInterface,
    )


class EstimateProbes(EstimateProbesInterface):
    """The default probes, in the order `vibey-gh estimate` runs them: software, agency,
    network, then the hardware series, which appends one sample to `journal`."""

    def build(
        self, cfg: GhConfig, *, stage_names: Sequence[str], journal: Path | None
    ) -> tuple[MaterialProbeInterface, ...]:
        estimate = cfg.estimate
        return (
            SoftwareProbe(cfg, pins=estimate.pins),
            AgencyProbe(cfg),
            NetworkProbe.from_config(estimate, stage_names),
            HardwareSeries(
                FitJournal(journal),
                window=estimate.hardware_window,
                minimum=estimate.hardware_minimum,
            ),
        )
