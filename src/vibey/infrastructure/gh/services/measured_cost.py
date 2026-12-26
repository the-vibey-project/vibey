# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The measured cost history of both lanes, held and rendered, never summed (#134)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.interfaces.measured_cost_interface import (
    MeasuredCostInterface,
)


@dataclass(frozen=True)
class MeasuredCost(MeasuredCostInterface):
    """The cost history C(o) would integrate over (#134 scope 3), both lanes apart:
    paid-lane dollars and local-lane generation-seconds are never summed, because no
    exchange rate between them is declared. With no arguments, nothing was read."""

    paid_dollars: float | None = None
    generation_seconds: float | None = None
    window_seconds: float | None = None
    ledger: Path | None = None
    problems: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "paid_dollars": self.paid_dollars,
            "generation_seconds": self.generation_seconds,
            "window_seconds": self.window_seconds,
            "ledger": None if self.ledger is None else str(self.ledger),
            "problems": list(self.problems),
        }

    def describe(self) -> str:
        if self.ledger is None:
            return "not read — no billing ledger was given to this estimate"
        why = "; ".join(self.problems)
        if self.paid_dollars is None and self.generation_seconds is None:
            why = why or "the billing ledger holds no spend and no timed local turn"
            return f"unknown — {why} ({self.ledger})"
        paid = "unknown" if self.paid_dollars is None else f"${self.paid_dollars:.2f}"
        local = (
            "unknown generation-seconds"
            if self.generation_seconds is None
            else f"{self.generation_seconds:.1f} generation-seconds"
        )
        window = (
            "an untimed window" if self.window_seconds is None else f"{self.window_seconds:.0f}s"
        )
        text = f"paid lane {paid}, local lane {local}, over {window} of {self.ledger}"
        return f"{text} — {why}" if why else text
