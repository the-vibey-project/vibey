# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wind-down orchestration: what happens when a build engine exits with
EXIT_CODE_WIND_DOWN instead of finishing (handoff-protocol.md §3, §6).

The pipeline, in order, is the whole point of the no-loss design:

1. Load this cycle's BUILD ledger range and write it, complete and
   verbatim, to ``<worktree>/.vibey/handoff/ledger.jsonl`` -- the
   incoming engine always gets the full conversation being handed off,
   never just the brief.
2. Produce a brief with the deterministic floor producer (the outgoing
   engine is winding down; asking it for prose is optional quality, the
   floor is guaranteed correctness) and verify it through the gate
   escalation ladder (STRICT x3 -> FULL_TRANSCRIPT -> HUMAN).
3. A gate that ends in HUMAN parks the job -- a handoff that fails the
   no-loss gate is never a silent partial.
4. Bound the livelock (TooManyWindDowns -> park) and select the next
   engine via RotationHandoffService.
5. Persist the HandoffEnvelope, then enqueue the follow-up
   ``build.implement`` whose payload carries the rendered seed prompt, the
   digests of the run inputs the outgoing run was given (``HANDOFF_INPUTS_KEY``,
   ``[]`` when none; SP-LOOPS Phase 3c), and whose requirement excludes the
   engine that wound down. The pin is a handoff check beside the gate, not a
   gate rule (operator ruling OR-5); ``noloss.verify`` is unchanged.

The winding-down job itself settles Success: wind-down is a graceful
capacity event, not a failure, and must not burn the escalation ladder.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import nullcontext, suppress
from pathlib import Path
from uuid import UUID, uuid4

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.stop_summary import StopSummary
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.too_many_wind_downs import TooManyWindDowns
from vibey.application.engine.services.deterministic_brief_producer import (
    DeterministicBriefProducer,
)
from vibey.application.engine.services.handoff_outcome import HandoffOutcome
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.handoff_store_interface import (
    HandoffStoreInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.application.engine.services.interfaces.wind_down_orchestrator_interface import (
    WindDownOrchestratorInterface,
)
from vibey.application.engine.services.rotation_handoff_service import RotationHandoffService
from vibey.application.engine.services.seed_prompt import SeedPrompt
from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.handoff_reason import HandoffReason
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.repo_state import RepoState
from vibey.domain.engine.services.budget_ledger import BudgetLedger as BudgetSnapshot
from vibey.domain.engine.services.handoff_inputs import HandoffInputs
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger_ref import LedgerRef
from vibey.domain.engine.services.run_input import RunInput


class WindDownOrchestrator(WindDownOrchestratorInterface):
    LedgerWriter = Callable[[Sequence[LedgerEvent], Path], LedgerRef]

    """Writes the full ledger to a file and returns its range reference --
infrastructure's ``write_full_ledger`` satisfies this shape."""

    @staticmethod
    def budget_from_events(events: Sequence[LedgerEvent]) -> BudgetSnapshot:
        """R8 (budget carry) requires the envelope's snapshot to equal the
        ledger's own BUDGET_SPENT sums, so derive it from the same events the
        gate will check rather than trusting any separate counter."""
        dollars = 0.0
        turns = 0
        for event in events:
            if event.kind is EventKind.BUDGET_SPENT:
                raw_dollars = event.payload.get("dollars", 0.0)
                raw_turns = event.payload.get("turns", 0)
                if isinstance(raw_dollars, int | float):
                    dollars += float(raw_dollars)
                if isinstance(raw_turns, int):
                    turns += raw_turns
        return BudgetSnapshot(
            turns_spent=turns, dollars_spent=dollars, max_turns=None, max_dollars=None
        )

    def __init__(
        self,
        *,
        ledger: LedgerReaderInterface,
        handoff_service: RotationHandoffService,
        handoffs: HandoffStoreInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        write_ledger: WindDownOrchestrator.LedgerWriter,
        objective: str = "See the accepted spec in .vibey/context/spec.md.",
        spec_constraints: Sequence[str] = (),
        tracer: TelemetryTracerInterface | None = None,
        metrics: TelemetryMetricsInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._handoff_service = handoff_service
        self._handoffs = handoffs
        self._jobs = jobs
        self._clock = clock
        self._write_ledger = write_ledger
        self._objective = objective
        self._spec_constraints = tuple(spec_constraints)
        self._tracer = tracer
        self._metrics = metrics

    async def execute(
        self,
        *,
        job: JobRecord,
        worktree_path: Path,
        engine_id: EngineId,
        effort: Effort,
        stop: StopSummary,
    ) -> Queue.Outcome:
        raw_count = job.payload.get("wind_down_count", 0)
        wind_down_count = raw_count if isinstance(raw_count, int) else 0
        work_item_id = job.work_item_id or ""

        # The handoff hands off THIS cycle's BUILD conversation. Other
        # phases speak their own payload dialects (design's QuestionAsked
        # carries item_id/stage, closed by human gates, not by handoff
        # closables), and earlier cycles were sealed by their own reviews
        # -- mixing them into the gate would check the wrong closures.
        everything = await self._ledger.all_for_project(job.project_id)
        events = tuple(
            event for event in everything if event.cycle == job.cycle and event.phase is Phase.BUILD
        )
        # The run inputs the outgoing run was given, pinned for the follow-up (SP-LOOPS Phase
        # 3c): a handoff check beside the gate, not a gate rule (OR-5). A pin that cannot be
        # read parks here, before anything is recorded, as a failed gate does.
        try:
            # Matched on the job alone, across cycles: the given event is recorded under the
            # project's cycle, which can differ from the job's (review N7).
            pinned_inputs = HandoffInputs.handoff_inputs().pinned(everything, job.id) or ()
        except ValueError as exc:
            return Park(
                HumanGateRequest(
                    kind="handoff_gate_failed",
                    prompt=(
                        f"work item {work_item_id!r} wound down on {engine_id.value} but the "
                        f"run inputs it was given cannot be pinned for the next engine: {exc}. "
                        "How should the handoff proceed?"
                    ),
                )
            )
        budget = WindDownOrchestrator.budget_from_events(events)
        ref = self._write_ledger(events, worktree_path / ".vibey" / "handoff" / "ledger.jsonl")

        producer = DeterministicBriefProducer(
            events=events,
            objective=self._objective,
            spec_constraints=self._spec_constraints,
            extra_remaining=stop.remaining_work,
        )
        handoff_context = (
            self._tracer.trace_handoff(from_engine=engine_id)
            if self._tracer is not None
            else nullcontext()
        )
        with handoff_context as span:
            outcome = await HandoffOutcome.produce_and_verify_handoff(
                producer=producer,
                ledger=events,
                ref=ref,
                budget=budget,
                spec_constraints=self._spec_constraints,
            )
            if not outcome.result.ok:
                for violation in outcome.result.violations:
                    self._record_handoff_failure(job.project_id, violation.rule.value)
                if span is not None:
                    span.set_attribute("gate_ok", False)
                violations = "; ".join(v.detail for v in outcome.result.violations) or "unknown"
                return Park(
                    HumanGateRequest(
                        kind="handoff_gate_failed",
                        prompt=(
                            f"work item {work_item_id!r} wound down on {engine_id.value} but the "
                            f"no-loss gate failed even in full-transcript mode: {violations}. "
                            "How should the handoff proceed?"
                        ),
                    )
                )

            try:
                decision = await self._handoff_service.handle_wind_down(
                    project_id=job.project_id,
                    work_item_id=work_item_id,
                    current_engine=engine_id,
                    requirement=JobRequirement(effort=effort),
                    wind_down_count=wind_down_count,
                    ledger_snapshot={
                        "remaining_work": [item.text for item in outcome.brief.remaining]
                    },
                    brief=outcome.brief,
                )
            except TooManyWindDowns as exc:
                if span is not None:
                    span.set_attribute("gate_ok", True)
                    span.set_attribute("handoff_outcome", "too_many_wind_downs")
                return Park(HumanGateRequest(kind="too_many_wind_downs", prompt=str(exc)))
            if span is not None:
                span.set_attribute("gate_ok", True)
                span.set_attribute("to_engine", decision.next_engine.value)

        envelope = HandoffEnvelope(
            schema_version=1,
            handoff_id=uuid4(),
            project_id=job.project_id,
            cycle=job.cycle,
            phase=Phase.BUILD,
            from_engine=engine_id,
            to_engine=decision.next_engine,
            reason=HandoffReason.ROTATION,
            produced_at=self._clock.now(),
            brief=outcome.brief,
            repo_state=RepoState(
                branch="",
                head_sha="",
                worktree_path=str(worktree_path),
                dirty_paths=(),
                last_savepoint=None,
                integration_branch=None,
            ),
            ledger_ref=ref,
            budget=budget,
            gate=outcome.result,
        )
        await self._handoffs.record(envelope)

        seed_prompt = SeedPrompt.render_seed_prompt(outcome.brief)
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=Job.idempotency_key(
                    job.project_id,
                    job.cycle,
                    "build.implement",
                    f"{work_item_id}:wind-down:{decision.wind_down_count}",
                ),
                work_item_id=job.work_item_id,
                payload={
                    **job.payload,
                    "seed_prompt": seed_prompt,
                    RunInput.HANDOFF_INPUTS_KEY: list(pinned_inputs),
                    "wind_down_count": decision.wind_down_count,
                    "previous_engine_id": engine_id.value,
                },
                requirement={"excluded_engine_ids": (engine_id.value,)},
            )
        )
        return Success(
            {
                "work_item_id": work_item_id,
                "wind_down": True,
                "handoff_id": str(envelope.handoff_id),
                "next_engine": decision.next_engine.value,
            }
        )

    def _record_handoff_failure(self, project_id: UUID, rule_id: str) -> None:
        if self._metrics is None:
            return
        with suppress(Exception):
            self._metrics.record_handoff_gate_failure(project_id, rule_id)
