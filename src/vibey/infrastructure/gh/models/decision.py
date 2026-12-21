# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Decision:
    """One admission, with everything needed to re-derive it."""

    at: float
    verdict: str
    reason: str
    payload_bytes: int
    deadline_s: float
    queue_depth: int
    slots: float
    base_s: float
    rate_s_per_kb: float
    samples: int
    projected_wait_s: float
    projected_service_s: float
    headroom_gb: float
    free_gb: float
    model: str
    notes: tuple[str, ...] = field(default=())
