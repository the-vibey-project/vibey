# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Gate escalation: STRICT (up to 3 attempts, regenerating with the
specific violations fed back) -> FULL_TRANSCRIPT (one attempt, the whole
range inlined) -> HUMAN (the job parks). handoff-protocol.md §6.4."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from vibey.application.engine.services.interfaces.brief_producer_interface import (
    BriefProducerInterface,
)
from vibey.application.engine.services.interfaces.handoff_outcome_interface import (
    HandoffOutcomeInterface,
)
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.violation import Violation
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.ledger_ref import LedgerRef
from vibey.domain.engine.services.noloss import Noloss


@dataclass(frozen=True, slots=True)
class HandoffOutcome(HandoffOutcomeInterface):
    MAX_STRICT_ATTEMPTS = 3

    result: GateResult
    brief: HandoffBrief

    @staticmethod
    async def produce_and_verify_handoff(
        *,
        producer: BriefProducerInterface,
        ledger: Sequence[LedgerEvent],
        ref: LedgerRef,
        budget: BudgetSnapshot,
        spec_constraints: Sequence[str] = (),
    ) -> HandoffOutcome:
        attempt = 1
        mode = GateMode.STRICT
        violations: tuple[Violation, ...] = ()

        while True:
            brief = await producer.produce(attempt=attempt, mode=mode, violations=violations)
            result = Noloss.verify(
                ledger=ledger,
                brief=brief,
                ref=ref,
                budget=budget,
                spec_constraints=spec_constraints,
                mode=mode,
                attempts=attempt,
            )

            if result.ok:
                return HandoffOutcome(result=result, brief=brief)

            if mode is GateMode.STRICT and attempt < HandoffOutcome.MAX_STRICT_ATTEMPTS:
                attempt += 1
                violations = result.violations
                continue

            if mode is GateMode.STRICT:
                # Exhausted STRICT attempts: one shot at FULL_TRANSCRIPT, which
                # auto-satisfies the closure rules by inlining the whole range.
                mode = GateMode.FULL_TRANSCRIPT
                attempt += 1
                violations = result.violations
                continue

            # FULL_TRANSCRIPT itself failed (R6/R8/R10 only) -- park on a human
            # gate rather than proceed on a failed gate.
            return HandoffOutcome(result=replace(result, mode=GateMode.HUMAN), brief=brief)
