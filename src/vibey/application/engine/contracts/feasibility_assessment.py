# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FeasibilityAssessment:
    """The conductor-facing projection of the family's feasibility verdict.

    ``status`` is one of ``feasible``, ``infeasible`` or ``unknown``.  A first
    repair exists only for a measured shortfall; an unknown coordinate is never
    turned into advice pretending the system measured it.
    """

    status: str
    blocked_at: str | None
    first_repair: str | None
    confidence: float
    required: int
    required_measured: int
