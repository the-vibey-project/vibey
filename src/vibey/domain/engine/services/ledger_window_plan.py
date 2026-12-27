# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which runs of a ledger are due to be sealed (vibey#114; ADR-0122 decision 4, proposed).

Windows are a fixed number of records aligned to seq, so a replay names the same ranges
and two sealers can never cut overlapping segments. Only a window wholly older than the
raw tier is due.
"""

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.ledger_window_plan_interface import (
    LedgerWindowPlanInterface,
)


@dataclass(frozen=True, slots=True)
class LedgerWindowPlan(LedgerWindowPlanInterface):
    window: int

    def __post_init__(self) -> None:
        if self.window < 1:
            raise ValueError(f"a ledger window holds at least one record, not {self.window}")

    def due(self, latest_seq: int, *, standard_n: int) -> tuple[tuple[int, int], ...]:
        if standard_n < 1:
            raise ValueError("the newest record always stays raw: standard_n must be >= 1")
        whole = max(latest_seq - standard_n, 0) // self.window
        return tuple((k * self.window + 1, (k + 1) * self.window) for k in range(whole))
