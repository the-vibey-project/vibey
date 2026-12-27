# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Seeding the engine that takes a BUILD job over from another engine (ADR-0070, ADR-0005).

A capacity rejection (`CreditsExhausted` or a window), an engine failover or an engine
failure re-queues the same job, and selection then gives it to a different engine. That
engine cannot resume the first one's session, so without a seed it starts the item from the
item's own prompt and whatever the worktree holds: the decisions, the open questions and the
work already done live only in the ledger. CLAUDE.md's non-negotiable is that a handoff goes
through the no-loss gate and is a retry, an escalation or a human gate -- never a silent
partial -- so the takeover is seeded exactly as a wind-down's follow-up is (`wind_down.py`):

1. This cycle's BUILD ledger is written, complete and verbatim, to
   `<worktree>/.vibey/handoff/ledger.jsonl`.
2. The deterministic floor producer builds the brief and `produce_and_verify_handoff` gates it
   (STRICT x3, FULL_TRANSCRIPT, HUMAN).
3. A gate that ends in HUMAN replaces the job's run with a human gate.
4. Otherwise the rendered brief goes in front of the item's prompt.

The rotation is read off the job itself: `JobRecord.assigned_engine` is the engine that last
held it (selection overwrites the stored value, never the record the handler was given), so a
different engine now is a takeover. A first attempt, a retry on the same engine and a
wind-down follow-up (which carries its own seed) are none of this class's business. It is
stateless and re-derives the brief at each claim, so a replay seeds the same way.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.rotation_seed import RotationSeed
from vibey.application.engine.services.deterministic_brief_producer import (
    DeterministicBriefProducer,
)
from vibey.application.engine.services.handoff_outcome import HandoffOutcome
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.rotation_seed_service_interface import (
    RotationSeedServiceInterface,
)
from vibey.application.engine.services.seed_prompt import SeedPrompt
from vibey.application.engine.services.wind_down_orchestrator import WindDownOrchestrator
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.ledger_ref import LedgerRef


class RotationSeedService(RotationSeedServiceInterface):
    """Declared by `interfaces/rotation_seed_interface.py`."""

    ROTATION_SEED_GATE_KIND = "handoff_gate_failed"

    """The kind a failed handoff gate already raises (`wind_down.py`), so one answer shape serves."""

    LedgerWriter = Callable[[Sequence[LedgerEvent], Path], LedgerRef]

    def __init__(
        self,
        *,
        ledger: LedgerReaderInterface,
        write_ledger: RotationSeedService.LedgerWriter,
        objective: str = "See the accepted spec in .vibey/context/spec.md.",
        spec_constraints: Sequence[str] = (),
    ) -> None:
        self._ledger = ledger
        self._write_ledger = write_ledger
        self._objective = objective
        self._spec_constraints = tuple(spec_constraints)

    async def seed(
        self, job: JobRecord, *, worktree_path: Path, engine_id: EngineId
    ) -> RotationSeed | None:
        previous = job.assigned_engine
        if previous is None or previous == engine_id.value:
            return None
        # The handoff hands off THIS cycle's BUILD conversation, as the wind-down does:
        # other phases speak their own payload dialects and earlier cycles were sealed.
        everything = await self._ledger.all_for_project(job.project_id)
        events = tuple(
            event for event in everything if event.cycle == job.cycle and event.phase is Phase.BUILD
        )
        ref = self._write_ledger(events, worktree_path / ".vibey" / "handoff" / "ledger.jsonl")
        outcome = await HandoffOutcome.produce_and_verify_handoff(
            producer=DeterministicBriefProducer(
                events=events,
                objective=self._objective,
                spec_constraints=self._spec_constraints,
            ),
            ledger=events,
            ref=ref,
            budget=WindDownOrchestrator.budget_from_events(events),
            spec_constraints=self._spec_constraints,
        )
        if not outcome.result.ok:
            violations = "; ".join(v.detail for v in outcome.result.violations) or "unknown"
            return RotationSeed(
                previous_engine=previous,
                gate_mode=outcome.result.mode.value,
                gate_attempts=outcome.result.attempts,
                gate=HumanGateRequest(
                    kind=RotationSeedService.ROTATION_SEED_GATE_KIND,
                    prompt=(
                        f"work item {job.work_item_id!r} moved from {previous} to "
                        f"{engine_id.value}, but the no-loss gate failed even in full-transcript "
                        f"mode: {violations}. How should the handoff proceed?"
                    ),
                ),
            )
        return RotationSeed(
            prompt=SeedPrompt.render_seed_prompt(outcome.brief),
            previous_engine=previous,
            gate_mode=outcome.result.mode.value,
            gate_attempts=outcome.result.attempts,
        )
