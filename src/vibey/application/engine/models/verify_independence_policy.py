# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class VerifyIndependencePolicy:
    """What lets a one-engine pool verify its own work, on the record.

    No interface beside this class (ADR-0016): it declares no behaviour to
    implement -- it is a frozen value the composition root hands the handler,
    like its sibling ``VerifyRepairPolicy`` above. The behavioural seam it
    rides on is ``EngineProvider`` in ``application/interfaces/engines.py``,
    which is where ``pool`` is declared.

    ``pool`` is the worker's dispatchable engines (``SelectingEngineProvider.pool``)
    and ``clock`` timestamps the ledger decision. They travel together
    because neither is any use alone: the waiver is only ever granted when
    it can also be *written down*, so a non-independent diff review can
    never be a silent one. Without this policy the handler keeps the strict
    rule, which is the right default for any pool it does not know about.
    """

    pool: frozenset[EngineId]
    clock: ClockInterface
