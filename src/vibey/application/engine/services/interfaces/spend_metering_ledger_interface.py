# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface


@runtime_checkable
class SpendMeteringLedgerInterface(BuildLedgerInterface, Protocol):
    """A ``BuildLedger`` that also meters the spend recorded through it.

    ``application/engine_selection.py::SpendMeteringLedger`` implements it: it
    forwards every event to the ledger it wraps, unchanged, and sums what
    ``domain/phase_timing.py::LedgerSpendRule`` says each one spent. One is
    built per BUILD job, so ``dollars`` is that job's engine session spend --
    what ``RotationRecordingHandler`` charges to the selected engine's health
    record once the job settles.
    """

    @property
    def dollars(self) -> float:
        """The dollars recorded through this ledger so far."""
        ...
