# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the phase-timing projection: how long each phase visit
took and what it spent, measured from the ledger rather than estimated.

These seams name the ledger's own vocabulary (``LedgerEvent``, ``Phase``) and
nothing that consumes them, the same way ``application/interfaces/ledger.py``
names ``LedgerEvent``. The value objects are declared here as read-only
Protocols so a consumer -- the forecast slice of issue #88 -- can depend on
the shape without depending on ``domain/phase_timing.py``.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PhaseSpendInterface(Protocol):
    """What a span of the ledger spent, by the budget brake's own rule."""

    dollars: float

    turn_completed_events: int

    budget_turns: int

    def plus(self, other: PhaseSpendInterface) -> PhaseSpendInterface:
        """The sum of two spends. Never mutates either operand."""
        ...
