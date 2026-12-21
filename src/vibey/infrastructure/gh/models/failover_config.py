# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field

from vibey.infrastructure.gh.models.seat import Seat


@dataclass(frozen=True)
class FailoverConfig:
    # Off until the operator writes the file and says so; the engine never assumes a
    # machine wants its seat managed (doctrine 10: never assumed, always confirmed).
    enabled: bool = False
    # Exit 0 = the paid lane is alive. The 296ms "Credit balance is too low" refusal
    # (vibey-gh#201) is exactly what this command exists to distinguish from health.
    paid_probe: str = ""
    interval_seconds: int = 300
    seats: tuple[Seat, ...] = field(
        # The sovereign default engine on GPT-OSS; qwenloop, its opt-in Qwen twin, is a
        # seat an operator names in the config file (vibey ADR-0064).
        default_factory=lambda: (Seat(name="gptossloop", launch="gptossloop run"),)
    )
