# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass

from vibey.infrastructure.gh.services.interfaces.slot_bounds_interface import SlotBoundsInterface


@dataclass(frozen=True)
class SlotBounds(SlotBoundsInterface):
    """What a step must stay inside to count, as `[local_models]` declares it (12.c)."""

    #: Peak wired memory as a share of physical memory. Wired, not resident: a model served
    #: on unified memory is wired through Metal, and swap cannot touch it (8.j).
    wired_ceiling_fraction: float = 0.80
    #: Swap-outs may grow to this multiple of the one-slot rate ...
    swap_growth_factor: float = 2.0
    #: ... and are never judged below this rate, in MB per minute, so a quiet baseline does
    #: not turn background noise into a breach.
    swap_floor_mb_per_minute: float = 64.0
    #: Structural agreement with the one-slot answers may fall this far below the one-slot
    #: run's agreement with itself, and no further.
    fidelity_tolerance: float = 0.05
    #: A step "improves" only when it beats the best so far by this share.
    min_throughput_gain: float = 0.10
    #: Evidence older than this many days is stale.
    max_evidence_age_days: float = 30.0

    def as_dict(self) -> dict[str, float]:
        return asdict(self)
