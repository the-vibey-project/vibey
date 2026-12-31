# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``build.implement`` handler (M6 task 6.4): engine selection
(single injected adapter for now -- full rotation wiring is a later task,
same position design.interview's "interviewer" was in after M5), worktree
creation, agent-surface provisioning, run, tail, and ledger persistence.

Effort escalates by attempt using the same pure ladder domain/effort.py
built in M1 -- an exhausted ladder parks for a human gate rather than
failing outright, since attempt 7 means autonomous escalation has nothing
left to try.

Forced rotation (task 6.6): when an attempt's effort crosses a tier
boundary (attempts 3 and 5 per BUILD_LADDER), ``forces_rotation`` returns
True and the handler enforces that the injected engine differs from the
previous attempt's engine.  The constraint is checked, not performed --
``BuildImplementHandler`` receives a single ``EngineAdapter``, so real
rotation (selecting from a pool) is a caller responsibility not yet built
in BUILD.  This is the same "documented, not faked" approach
``build.verify``'s must-differ-from-implementer constraint uses.

On success, enqueues build.verify (task 6.5) against the same worktree, so
implement never leaves a completed item with no next step queued -- the same
pattern design_handler.py's follow-up enqueue and visual_handler.py's
inventory->plan chaining use.

ULTRA (ADR-0063): while the project's ULTRA run is active, every pass runs at
``Effort.ULTRA`` and the ladder is not consulted, so it never parks for length. A
pass that completes is a checkpoint: the handler commits the item's worktree (so the
next pass, which re-creates the worktree from its branch, starts from it), enqueues
the checks (build.verify) as always, records
``UltraPassCompleted`` and enqueues the next pass under its own job key, after the
checks. The operator's Stop ends the run at the next pass boundary, and the budget
brake parks it at a declared cap; a run with no dollar cap waits for one unless the
no-cap declaration stands.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Final
from uuid import UUID, uuid4

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.prepared_capabilities import PreparedCapabilities
from vibey.application.engine.contracts.run_inputs import RunInputs
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.contracts.run_web_access import RunWebAccess
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.build_brief import BuildBrief
from vibey.application.engine.services.build_dependency_wait import BuildDependencyWait
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.dependency_wait import DependencyWait
from vibey.application.engine.services.interfaces.budget_source_interface import (
    BudgetSourceInterface,
)
from vibey.application.engine.services.interfaces.build_checkpoint_interface import (
    BuildCheckpointInterface,
)
from vibey.application.engine.services.interfaces.build_implement_handler_interface import (
    BuildImplementHandlerInterface,
)
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.build_provisioner_interface import (
    BuildProvisionerInterface,
)
from vibey.application.engine.services.interfaces.build_worktrees_interface import (
    BuildWorktreesInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.gate_preflight_interface import (
    GatePreflightInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.loop_capabilities_interface import (
    LoopCapabilitiesInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.rotation_seed_service_interface import (
    RotationSeedServiceInterface,
)
from vibey.application.engine.services.interfaces.run_inputs_service_interface import (
    RunInputsServiceInterface,
)
from vibey.application.engine.services.interfaces.run_web_grants_interface import (
    RunWebGrantsInterface,
)
from vibey.application.engine.services.interfaces.skills_context_compiler_interface import (
    SkillsContextCompilerInterface,
)
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.application.engine.services.run_outcome import RunOutcome
from vibey.application.engine.services.wind_down_orchestrator import WindDownOrchestrator
from vibey.capabilities.runners.models.capability_resolution_error import CapabilityResolutionError
from vibey.capabilities.runners.models.snapshot_document_error import SnapshotDocumentError
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.escalation_exhausted import EscalationExhausted
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.models.handoff_inputs_missing import HandoffInputsMissing
from vibey.domain.engine.models.input_store_error import InputStoreError
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provision_spec import ProvisionSpec
from vibey.domain.engine.models.ultra_state import UltraState
from vibey.domain.engine.models.ultra_verdict import UltraVerdict
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.effort_support import EffortSupport
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.interfaces.ultra_pass_interface import UltraPassInterface
from vibey.domain.engine.services.interfaces.ultra_policy_interface import UltraPolicyInterface
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.loop_capabilities_record import LoopCapabilitiesRecord
from vibey.domain.engine.services.plan_reference_checker import PlanReferenceChecker
from vibey.domain.engine.services.run_input import RunInput
from vibey.domain.engine.services.ultra import Ultra


class BuildImplementHandler(BuildImplementHandlerInterface):
    _EMPTY_PROVISION_SPEC = ProvisionSpec((), ())

    PROJECT_CONFIG: Final = "vibey.toml"

    """The project's file in the worktree: the only project input to a run's capability snapshot, and
it may only narrow what the person's own `[loops]` gives (ADR-0101)."""

    def __init__(
        self,
        *,
        worktrees: BuildWorktreesInterface,
        provisioner: BuildProvisionerInterface,
        engine: EngineAdapterInterface,
        ledger: BuildLedgerInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        provision_spec: ProvisionSpec = _EMPTY_PROVISION_SPEC,
        capacity_backoff: timedelta = timedelta(minutes=5),
        dependency_wait: timedelta = BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT,
        specs: DesignSpecRepositoryInterface | None = None,
        budget_source: BudgetSourceInterface | None = None,
        wind_down: WindDownOrchestrator | None = None,
        human_gates: HumanGateRepositoryInterface | None = None,
        skills_context: SkillsContextCompilerInterface | None = None,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        tracer: TelemetryTracerInterface | None = None,
        measurements: MeasurementPortInterface | None = None,
        run_deadline: timedelta | None = None,
        ultra_ledger: LedgerReaderInterface | None = None,
        checkpoint: BuildCheckpointInterface | None = None,
        ultra_policy: UltraPolicyInterface = Ultra.ultra_policy(),
        inputs: RunInputsServiceInterface | None = None,
        capabilities: LoopCapabilitiesInterface | None = None,
        web: RunWebGrantsInterface | None = None,
        rotation_seed: RotationSeedServiceInterface | None = None,
        isolation: IsolationLevel = IsolationLevel.WORKTREE,
        preflight: GatePreflightInterface | None = None,
        declared: DeclaredRunner = DeclaredRunner(),
    ) -> None:
        self._declared = declared
        # Seeds the engine that takes a retried job over from another one (ADR-0070). None
        # is today's handling: the item's own prompt alone.
        self._rotation_seed = rotation_seed
        # The project's configured level (`[isolation] level`): what each session asks the
        # engine adapter for, and the adapter refuses a session it cannot give.
        self._isolation = isolation
        self._preflight = preflight
        self._inputs = inputs
        self._capabilities = capabilities
        self._web = web
        self._correlation = correlation
        self._ultra_ledger = ultra_ledger
        self._checkpoint = checkpoint
        self._ultra = ultra_policy
        self._worktrees = worktrees
        self._provisioner = provisioner
        self._engine = engine
        self._ledger = ledger
        self._jobs = jobs
        self._clock = clock
        self._provision_spec = provision_spec
        self._capacity_backoff = capacity_backoff
        self._dependency_wait = dependency_wait
        self._specs = specs
        self._budget_source = budget_source
        self._wind_down = wind_down
        self._human_gates = human_gates
        self._skills_context = skills_context
        self._tracer = tracer
        self._measurements = measurements
        self._run_deadline = run_deadline

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "build.implement":
            return Failure(FailureClass.VIBEY, "expected build.implement job")
        if job.work_item_id is None:
            return Failure(FailureClass.VIBEY, "build.implement job is missing work_item_id")

        # Not a failure and not an attempt (a defer hands the attempt back): the item starts
        # when what it builds on is on the integration branch, so its worktree is cut from that
        # code. (The worker also asks before choosing an engine; this is the same answer for a
        # handler used on its own.)
        deferral = await DependencyWait(
            jobs=self._jobs, clock=self._clock, wait=self._dependency_wait
        ).deferral(job)
        if deferral is not None:
            return deferral

        # Before the cycle's first engine session: a command that cannot start would fail
        # every item it gates, after each had been paid for.
        if self._preflight is not None:
            unstartable = await self._preflight.check(job)
            if unstartable is not None:
                return Park(unstartable)

        base_effort = EffortSupport.PHASE_BASE_EFFORT[Phase.BUILD]
        ultra_pass: UltraPassInterface | None = None
        if self._ultra_ledger is not None:
            state = self._ultra.state(await self._ultra_ledger.all_for_project(job.project_id))
            if state.active or Ultra.ULTRA_PAYLOAD_KEY in job.payload:
                stopped = await self._ultra_gate(job, state)
                if stopped is not None:
                    return stopped
                ultra_pass = self._ultra.pass_of(job.work_item_id, job.payload)
        # ULTRA is chosen, never climbed into; and the ladder is not consulted, so an
        # ULTRA pass never parks for running long.
        effort = (
            Effort.ULTRA if ultra_pass is not None else await self._ladder_effort(job, base_effort)
        )
        if isinstance(effort, Park):
            return effort

        message = (
            f"chore(ultra): pass {ultra_pass.number} of {ultra_pass.work_item_id}"
            if ultra_pass is not None
            else f"chore(vibey): {self._engine.descriptor.engine_id.value} run on "
            f"{job.work_item_id}"
        )
        outcome = await self._run(
            job, base_effort, effort, ultra=ultra_pass is not None, message=message
        )
        if isinstance(outcome, Success) and ultra_pass is not None:
            await self._next_pass(job, ultra_pass, outcome)
        return outcome

    async def _ultra_gate(self, job: JobRecord, state: UltraState) -> Queue.Outcome | None:
        """Stop and the missing cap end or park the pass here; the brake parks it in
        `_run`, exactly as for any BUILD session. `None` runs the pass."""
        budget = (
            await self._budget_source.current(job.project_id, job.cycle)
            if self._budget_source is not None
            else BudgetLedger(turns_spent=0, dollars_spent=0.0, max_turns=None, max_dollars=None)
        )
        verdict = self._ultra.decide(state, budget)
        if verdict is UltraVerdict.OPERATOR_STOP:
            return Success({"work_item_id": job.work_item_id, "ultra": "stopped"})
        if verdict is UltraVerdict.NEEDS_CAP:
            return Park(
                HumanGateRequest(
                    kind="ultra_needs_cap",
                    prompt=(
                        "an ULTRA run needs a dollar cap: set one with `vibey budget set "
                        "--max-cycle-dollars N`, or declare no cap on the host with "
                        "`vibey budget no-cap`, then answer anything to continue."
                    ),
                )
            )
        return None

    async def _next_pass(
        self, job: JobRecord, ultra_pass: UltraPassInterface, outcome: Success
    ) -> None:
        """ "Done" is a checkpoint: record the pass, then enqueue the next one after the
        checks the pass just enqueued. Idempotent by the next pass's job key."""
        following = ultra_pass.next()
        key = following.job_key(job.project_id, job.cycle)
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=self._engine.descriptor.engine_id,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.ULTRA_PASS_COMPLETED.value,
                at=self._clock.now(),
                payload={
                    "work_item_id": ultra_pass.work_item_id,
                    "pass": ultra_pass.number,
                    "commit": outcome.result.get("commit"),
                    "next_job_key": key,
                },
            ),
        )
        verify_id = outcome.result.get("verify_job_id")
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=key,
                work_item_id=job.work_item_id,
                # The repair this pass ran is finished: a pass that still named it would
                # read as a live repair and hold the verify it waits on.
                payload={
                    **{k: v for k, v in job.payload.items() if k != "repair_finding_id"},
                    Ultra.ULTRA_PAYLOAD_KEY: following.number,
                },
                depends_on=(UUID(str(verify_id)),) if verify_id else (job.id,),
            )
        )

    async def _ladder_effort(self, job: JobRecord, base_effort: Effort) -> Effort | Park:
        try:
            return EffortSupport.effort_for_attempt(base_effort, job.attempts)
        except EscalationExhausted:
            # An answered gate can extend the ladder: further attempts run
            # at the ladder's top effort until the granted bound. Without
            # this contract the park was a dead end -- answering un-parked
            # the job, attempts were still past the ladder, and it parked
            # again forever.
            granted = None
            if self._human_gates is not None:
                gate = await self._human_gates.latest_for_job(job.id)
                if gate is not None and gate.answer is not None:
                    granted = BuildVerifyHandler.granted_limit(gate.answer, "max_attempts")
            if (granted is None or job.attempts > granted) and not await self._requeued(job):
                return Park(
                    HumanGateRequest(
                        kind=Job.ESCALATION_EXHAUSTED_GATE_KIND,
                        prompt=(
                            f"work item {job.work_item_id!r} exhausted the escalation "
                            f"ladder after {job.attempts} attempts. Grant more by "
                            f"answering --raw '{{\"max_attempts\": {job.attempts + 3}}}' "
                            "(they run at the ladder's top effort), or fix the item by "
                            "hand and answer anything to let the next verify pass."
                        ),
                    )
                )
            return EffortSupport.effort_for_attempt(
                base_effort, EffortSupport.BUILD_LADDER_EXHAUSTED
            )

    async def _requeued(self, job: JobRecord) -> bool:
        """Whether the job's latest gate is an answered `defect` gate: the worker raised it
        in place of this ladder's grant when the attempts had all failed alike, and its
        answer (`requeue`; an `abandon` cancels the job before it is claimed) runs the job
        at the ladder's top effort. Without this the requeue would park straight back on
        the ladder, with no new failure to tell it apart, and never run at all. Bounded by
        the queue's own attempt limit, which the defect gate never widens."""
        if self._human_gates is None:
            return False
        gate = await self._human_gates.latest_for_job(job.id, include_queue_gates=True)
        return gate is not None and gate.kind == Job.DEFECT_GATE_KIND and gate.answer is not None

    async def _run(
        self,
        job: JobRecord,
        base_effort: Effort,
        effort: Effort,
        *,
        ultra: bool,
        message: str,
    ) -> Queue.Outcome:
        item = str(job.work_item_id)  # checked in handle()
        if self._budget_source is not None:
            budget = await self._budget_source.current(job.project_id, job.cycle)
            if budget.any_exhausted and self._human_gates is not None:
                # An answered budget gate can raise the caps -- otherwise
                # the park is a dead end (retrying re-trips it forever).
                gate = await self._human_gates.latest_for_job(job.id)
                if gate is not None and gate.answer is not None:
                    dollars = BuildVerifyHandler.granted_amount(gate.answer, "max_dollars")
                    turns = BuildVerifyHandler.granted_limit(gate.answer, "max_turns")
                    budget = replace(
                        budget,
                        max_dollars=dollars if dollars is not None else budget.max_dollars,
                        max_turns=turns if turns is not None else budget.max_turns,
                    )
            if budget.any_exhausted:
                # The runaway brake: no engine session starts once the
                # cycle's ledger-recorded spend crosses its cap. The repair
                # storms burned real money because this check didn't exist.
                cap = f"${budget.max_dollars:.2f}" if budget.max_dollars is not None else "-"
                return Park(
                    HumanGateRequest(
                        kind="budget_exhausted",
                        prompt=(
                            f"cycle budget exhausted: ${budget.dollars_spent:.2f} spent "
                            f"of {cap} cap ({budget.turns_spent} turns). Answering "
                            '--raw \'{"max_dollars": '
                            f"{budget.dollars_spent + 10:.0f}}}' lifts the cap for this job "
                            "only; raise the project cap with `vibey budget set "
                            f"--max-cycle-dollars {budget.dollars_spent + 10:.0f}` on the "
                            "host, then answer --raw '{}'. Or stop here."
                        ),
                    )
                )
            if job.attempts > 1:
                projected = job.payload.get("projected_cost_per_attempt")
                if isinstance(projected, int | float) and budget.would_exceed(float(projected)):
                    cap = f"${budget.max_dollars:.2f}" if budget.max_dollars is not None else "?"
                    return Park(
                        HumanGateRequest(
                            kind="budget_exhausted",
                            prompt=(
                                f"work item {job.work_item_id!r} would exceed the cycle "
                                f"budget (${budget.dollars_spent:.2f} spent of "
                                f"{cap} cap) with projected cost "
                                f"${float(projected):.2f} for attempt {job.attempts}"
                            ),
                        )
                    )

        previous_engine_id = job.payload.get("previous_engine_id")
        if previous_engine_id is not None and job.attempts > 1 and not ultra:
            # Clamp: granted attempts past the ladder all sit at its top.
            previous_effort = EffortSupport.effort_for_attempt(
                base_effort, min(job.attempts - 1, EffortSupport.BUILD_LADDER_EXHAUSTED)
            )
            if EffortSupport.forces_rotation(previous_effort, effort):
                current_id = self._engine.descriptor.engine_id.value
                if current_id == previous_engine_id:
                    return Failure(
                        FailureClass.VIBEY,
                        f"forced rotation required at attempt {job.attempts} "
                        f"but engine {current_id!r} matches the previous attempt",
                    )

        base_ref = str(job.payload.get("base_ref", "HEAD"))
        try:
            worktree_path = await self._worktrees.create(item, base_ref=base_ref)
        except ForeignBranchRefused as refused:
            # The item's branch, or the base it would be cut from, cannot be proved this
            # project's. Building on it is how one delivery shipped another project's
            # history; no retry changes whose it is, so a person decides, now (ADR-0008).
            return Park(HumanGateRequest(kind=Job.FOREIGN_BRANCH_GATE_KIND, prompt=str(refused)))
        await self._provisioner.provision(worktree_path, self._provision_spec)

        # The accepted spec is published to the checkout's working tree, which a worktree cut
        # from a commit never sees, so the brief travels in the prompt itself.
        spec = await self._specs.load(job.project_id, job.cycle) if self._specs else None
        prompt = BuildImplementHandler._render_prompt(
            item,
            job.payload,
            self._rules_for(worktree_path),
            BuildBrief.render_work_item_brief(spec, job.payload),
            self._came_back_because(job),
        )
        # A wind-down seed is a gate-verified no-loss brief and must reach the
        # next engine byte-for-byte. Retrieval resumes on ordinary and repair
        # jobs; it never mutates this handoff contract.
        seed = job.payload.get("seed_prompt")
        if self._skills_context is not None and not (isinstance(seed, str) and seed):
            context = await self._skills_context.compile(job=job, worktree_path=worktree_path)
            await self._ledger.record(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                engine_id=None,
                correlation_id=self._correlation.for_project(job.project_id).value,
                event=EngineEvent(
                    kind=EventKind.ARTIFACT_PRODUCED.value,
                    at=self._clock.now(),
                    payload={
                        "artifact_type": "vibey_skills_context_packet",
                        **context.provenance,
                    },
                ),
            )
            if context.should_inject:
                prompt = f"{prompt.rstrip()}\n\n{context.markdown.lstrip()}"

        # An engine taking a retried job over from another (a capacity rejection, a failover or
        # an engine failure rotated it) cannot resume that session, so it is handed the gated
        # no-loss brief in front of the item's own prompt; a gate that ends in HUMAN parks the
        # job, never a silent partial. A wind-down follow-up carries its own seed.
        if self._rotation_seed is not None and not (isinstance(seed, str) and seed):
            takeover = await self._rotation_seed.seed(
                job, worktree_path=worktree_path, engine_id=self._engine.descriptor.engine_id
            )
            if takeover is not None:
                if takeover.gate is not None:
                    return Park(takeover.gate)
                await self._ledger.record(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    job_id=job.id,
                    engine_id=None,
                    correlation_id=self._correlation.for_project(job.project_id).value,
                    event=EngineEvent(
                        kind=EventKind.ARTIFACT_PRODUCED.value,
                        at=self._clock.now(),
                        payload={
                            "artifact_type": "vibey_rotation_seed",
                            "from_engine": takeover.previous_engine,
                            "to_engine": self._engine.descriptor.engine_id.value,
                            "gate_mode": takeover.gate_mode,
                            "gate_attempts": takeover.gate_attempts,
                        },
                    ),
                )
                prompt = f"{takeover.prompt}\n\n{prompt}"

        # The run's inputs (SP-LOOPS Phase 3): the person's pastes and files, written into the
        # worktree and fenced into the prompt as data, the same for every engine. A wind-down
        # seed stays a byte-exact prefix (the no-loss gate verified it). When the wind-down
        # pinned the inputs the outgoing run was given (Phase 3c), the run is given exactly
        # those and their section follows the seed; a pin that cannot be honoured parks the job
        # for a person, and a store that does not answer is a retry -- never a silent partial.
        # A seed with no pin (a job enqueued before the pin existed) keeps the seed alone.
        run_id = uuid4()
        folders: tuple[Path, ...] = ()
        if self._inputs is not None:
            handed_off = isinstance(seed, str) and bool(seed)
            pin = job.payload.get(RunInput.HANDOFF_INPUTS_KEY) if handed_off else None
            pinned: tuple[str, ...] | None = None
            if pin is not None:
                if not (
                    isinstance(pin, list | tuple)
                    and all(
                        isinstance(d, str) and RunInput.run_input_rule().is_digest(d) for d in pin
                    )
                ):
                    return Park(
                        HumanGateRequest(
                            kind=Job.HANDOFF_INPUTS_GATE_KIND,
                            prompt=(
                                f"work item {item!r} was handed off, but the run inputs its "
                                "payload pins are not a list of digests. How should it proceed?"
                            ),
                        )
                    )
                pinned = tuple(pin)
            try:
                given = await self._inputs.materialize(
                    job.project_id, run_id, worktree_path, job_id=job.id, pinned=pinned
                )
            except HandoffInputsMissing as missing:
                return Park(
                    HumanGateRequest(
                        kind=Job.HANDOFF_INPUTS_GATE_KIND,
                        prompt=(
                            f"work item {item!r} was handed off, but it cannot be given the run "
                            f"inputs the run it replaces was given: {missing}. Add the input "
                            "again or fix [inputs], then answer to retry."
                        ),
                    )
                )
            except (InputStoreError, UnknownProject, ConfigError) as refused:
                return Failure(
                    FailureClass.VIBEY, f"the run inputs could not be given to the run: {refused}"
                )
            if pinned is not None and given.digests != pinned:
                return Park(
                    HumanGateRequest(
                        kind=Job.HANDOFF_INPUTS_GATE_KIND,
                        prompt=(
                            f"work item {item!r} was handed off, but the run inputs it would be "
                            f"given ({len(given.digests)}) are not the {len(pinned)} the run it "
                            "replaces was given. How should it proceed?"
                        ),
                    )
                )
            if handed_off:
                if pinned is not None and given.prompt_section:
                    prompt = f"{seed}\n\n{given.prompt_section}"
            elif given.prompt_section:
                prompt = f"{prompt.rstrip()}\n\n{given.prompt_section}"
            folders = self._input_folders(given)

        # The run's locked capability snapshot (SP-LOOPS Phase 4, R1-R3, R9, R10), for a loop
        # whose runner takes one: resolved and written now, recorded before the engine starts,
        # and removed when the run ends, however it ends. A snapshot that cannot be resolved
        # parks the job for a person -- a run never starts without it -- and an OS error while
        # writing it is a retry.
        capabilities = self._capabilities
        prepared: PreparedCapabilities | None = None
        if capabilities is not None and self._engine.descriptor.capabilities_flag is not None:
            try:
                prepared = await asyncio.to_thread(
                    capabilities.prepare,
                    project_config=worktree_path / BuildImplementHandler.PROJECT_CONFIG,
                    folders=folders,
                )
            except (CapabilityResolutionError, ConfigError, SnapshotDocumentError) as refused:
                return Park(
                    HumanGateRequest(
                        kind=Job.LOOP_CAPABILITIES_GATE_KIND,
                        prompt=(
                            f"work item {item!r} was not started: its loop capability snapshot "
                            f"cannot be resolved: {refused}. Answer once it is fixed to retry."
                        ),
                    )
                )
            except OSError as failed:
                return Failure(
                    FailureClass.VIBEY,
                    f"the loop capability snapshot could not be written for the run: {failed}",
                )
        # The run's web access (SP-LOOPS Phase 6, Task 5): its own web-only grant, minted into
        # its own folder when a hub is running, or none and why. Opened and closed without an
        # await, so a cancellation can neither strand a minted grant nor slip the release in
        # ahead of the revocation; closed first, before the folder is released, on every exit.
        # A loop whose way to the hub is an MCP server is then given its `vibey-web` connector in
        # its snapshot, before the snapshot is recorded (Task 6, R3): also without an await.
        web: RunWebAccess | None = None
        try:
            if self._web is not None:
                web = self._web.open(run_id, prepared.folder if prepared is not None else None)
                if (
                    capabilities is not None
                    and prepared is not None
                    and self._engine.descriptor.web_connector
                ):
                    prepared = capabilities.grant_web(prepared, web)
            return await self._session(
                job,
                RunSpec(
                    run_id=run_id,
                    worktree_path=worktree_path,
                    prompt=prompt,
                    effort=effort,
                    isolation=self._isolation,
                    capabilities_file=prepared.document if prepared is not None else None,
                    web=web,
                    supersede_key=str(job.id),
                    attempt=job.attempts,
                ),
                prepared,
                ultra=ultra,
                message=message,
            )
        finally:
            try:
                if self._web is not None and web is not None:
                    self._web.close(web)
            finally:
                if capabilities is not None and prepared is not None:
                    await asyncio.to_thread(capabilities.release, prepared)

    async def _session(
        self,
        job: JobRecord,
        spec: RunSpec,
        prepared: PreparedCapabilities | None,
        *,
        ultra: bool,
        message: str,
    ) -> Queue.Outcome:
        """Records the snapshot the run is given, starts the engine, and settles the run."""
        item = str(job.work_item_id)
        run_id, worktree_path, effort = spec.run_id, spec.worktree_path, spec.effort
        if prepared is not None:
            await self._ledger.record(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                engine_id=self._engine.descriptor.engine_id,
                correlation_id=self._correlation.for_project(job.project_id).value,
                causation_id=run_id,
                event=EngineEvent(
                    kind=EventKind.LOOP_CAPABILITIES_SNAPSHOTTED.value,
                    at=self._clock.now(),
                    payload=LoopCapabilitiesRecord.loop_capabilities_record().payload(
                        run_id=run_id,
                        digest=prepared.digest,
                        plugins=prepared.plugins,
                        skills=prepared.skills,
                        skills_skipped=prepared.skills_skipped,
                        mcp_local=prepared.mcp_local,
                        mcp_remote=prepared.mcp_remote,
                        notices=len(prepared.notices),
                    ),
                ),
            )
        handle = await self._engine.start(spec)
        run_outcome = await RunOutcome.run_and_record(
            self._engine,
            self._ledger,
            job=job,
            handle=handle,
            correlation=self._correlation,
            tracer=self._tracer,
            deadline=self._run_deadline,
            measurements=self._measurements,
            clock=self._clock,
        )
        # Committed however the run ended: a retry re-creates the worktree from the branch,
        # so work left uncommitted would be wiped.
        commit = (
            await self._checkpoint.commit(worktree_path, message)
            if self._checkpoint is not None
            else None
        )

        if run_outcome.capacity_rejected:
            engine_id = self._engine.descriptor.engine_id.value
            return Defer(
                retry_at=self._clock.now() + self._capacity_backoff,
                detail=f"engine {engine_id} reported capacity rejection",
                capacity=True,
                capacity_state=run_outcome.capacity_state,
            )
        if self._wind_down is not None and run_outcome.exit_code == Engine.EXIT_CODE_WIND_DOWN:
            # Graceful wind-down: stop() first so the outgoing engine's
            # final snapshot (StopSummary.remaining_work) can feed the
            # brief, then hand the whole no-loss pipeline to the
            # orchestrator. This settles Success -- wind-down must never
            # burn the escalation ladder.
            stop = await self._engine.stop(handle)
            return await self._wind_down.execute(
                job=job,
                worktree_path=worktree_path,
                engine_id=self._engine.descriptor.engine_id,
                effort=effort,
                stop=stop,
            )
        exceeded = run_outcome.deadline_detail(self._engine.descriptor)
        if exceeded is not None:
            return Failure(FailureClass.ENGINE, exceeded)
        if not run_outcome.complete:
            # A run its own backend could not serve is not the work's failure, and no
            # retry fixes it: park for the human who can (exit 78, ADR-0038).
            misconfigured = run_outcome.misconfiguration_gate(self._engine.descriptor, item)
            if misconfigured is not None:
                return Park(misconfigured)
            if run_outcome.exit_code is None:
                return Failure(FailureClass.WORK, run_outcome.incomplete_detail())
            return Failure(
                self._engine.attribute(run_outcome.exit_code, run_outcome.diagnostic_tail),
                f"{run_outcome.incomplete_detail()} (exit code {run_outcome.exit_code})",
            )

        nothing = await self._unbuilt(job, worktree_path)
        if nothing is not None:
            return Failure(FailureClass.WORK, nothing)

        repair_finding_id = str(job.payload.get("repair_finding_id", ""))
        if repair_finding_id:
            # A completed repair session closes its finding as a repair
            # ticket; the follow-up verify decides whether the fix WORKED.
            # Without this, a repair that lands but leaves gates failing
            # keeps the finding open forever, and every later verify
            # defers behind "repair in flight" instead of raising the
            # next round -- the livelock the greeter4 live run exposed.
            await self._ledger.record(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                engine_id=self._engine.descriptor.engine_id,
                correlation_id=self._correlation.for_project(job.project_id).value,
                event=EngineEvent(
                    kind=EventKind.FINDING_RESOLVED.value,
                    at=self._clock.now(),
                    payload={
                        "finding_id": repair_finding_id,
                        "resolution": "repair session completed; awaiting re-verification",
                    },
                ),
            )

        verify = await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.verify",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "build.verify", str(job.id)
                ),
                work_item_id=job.work_item_id,
                payload=job.payload,
                requirement={"implementer_engine_id": self._engine.descriptor.engine_id.value},
                depends_on=(job.id,),
            )
        )
        result: dict[str, object] = {"work_item_id": job.work_item_id, "run_id": str(run_id)}
        if ultra:
            result["verify_job_id"] = str(verify.id)
            result["worktree_path"] = str(worktree_path)
            result["commit"] = commit
        return Success(result)

    async def _unbuilt(self, job: JobRecord, worktree_path: Path) -> str | None:
        """Why a run that reported completion built nothing that can be verified: its branch
        is unchanged, or a file the item was to write, and its checks name, is not there."""
        if self._checkpoint is not None and await self._checkpoint.changes(worktree_path) == ():
            return "the run reported completion but the branch has no change against its base"
        verification = job.payload.get("verification", {})
        commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()
        hints = job.payload.get("files_touched_hint", ())
        if not isinstance(commands, (list, tuple)) or not isinstance(hints, (list, tuple)):
            return None
        missing = PlanReferenceChecker().unwritten(
            [str(command) for command in commands],
            [str(hint) for hint in hints],
            exists=lambda path: (worktree_path / path).exists(),
            directory=lambda command: (
                DeclaredRunnerRules().runner_for(self._declared, command).working_directory
            ),
        )
        if not missing:
            return None
        return (
            "the run reported completion but did not write files its verification names: "
            + ", ".join(missing)
        )

    @staticmethod
    def _input_folders(given: RunInputs) -> tuple[Path, ...]:
        """The run's input folder (`.vibey/inputs/<run>/`, the one holding `attachments/` and
        `paste.md`), absolute, for the capability document's folders; none without inputs."""
        held = given.attachments_dir if given.attachments_dir is not None else given.paste_file
        return () if held is None else (held.parent.absolute(),)

    _HOUSE_RULES = (
        "House rules:\n"
        "- Keep every test under tests/; never create test files at the repo root.\n"
        "- Verification must pass in a clean checkout of this branch with nothing "
        "installed: no pip install, no network, no reliance on your own environment.\n"
        "- Never commit generated files (caches, coverage data, egg-info, build "
        "artifacts) or scratch notes; the deliverable files only.\n"
    )

    _NODE_HOUSE_RULES = (
        "House rules:\n"
        "- Put each test next to the code it covers, in the __tests__ directory the "
        "repository already uses: look at an existing one first, and do not create a tests/ "
        "directory or test files at the repo root.\n"
        "- Verification must pass in a clean checkout of this branch: no network and no "
        "reliance on your own environment. Run the repository's own npm scripts (see "
        "package.json), not pytest.\n"
        "- Never commit generated files (build output, caches, coverage data, "
        ".next, node_modules) or scratch notes; the deliverable files only.\n"
    )

    def _rules_for(self, worktree_path: Path) -> str:
        """The stack's house rules, with the verification rule replaced by the project's
        own when `[gates]` declares how its tests run."""
        rules = BuildImplementHandler._house_rules_for(worktree_path)
        if not self._declared.declared:
            return rules
        lines = rules.splitlines(keepends=True)
        verification = f"- {DeclaredRunnerRules().house_rule(self._declared)}\n"
        return "".join(
            verification if line.startswith("- Verification must pass") else line for line in lines
        )

    @staticmethod
    def _house_rules_for(worktree_path: Path) -> str:
        """Python's rules by default; the Node rules for a package.json repository with no
        pyproject.toml, the same test the decompose prompt uses."""
        is_node = (worktree_path / "package.json").exists() and not (
            worktree_path / "pyproject.toml"
        ).exists()
        return (
            BuildImplementHandler._NODE_HOUSE_RULES
            if is_node
            else BuildImplementHandler._HOUSE_RULES
        )

    _PREVIOUS_FAILURE_CHARS = 1500

    @staticmethod
    def _came_back_because(job: JobRecord) -> str:
        """The failure an earlier attempt ended on. A wait for capacity, and a stopped
        worker, say nothing about the work."""
        error = job.last_error
        if job.attempts < 2 or error is None:
            return ""
        if error.get("class") not in (FailureClass.WORK.value, FailureClass.ENGINE.value):
            return ""
        return str(error.get("detail", "")).strip()

    @staticmethod
    def _render_prompt(
        item_id: str,
        payload: Mapping[str, object],
        house_rules: str = _HOUSE_RULES,
        brief: str = "",
        previous: str = "",
    ) -> str:
        seed = payload.get("seed_prompt")
        if isinstance(seed, str) and seed:
            # A wind-down follow-up: the seed prompt was rendered from the
            # gate-verified brief and must reach the incoming engine verbatim
            # (every closable id appears in it by construction).
            return seed
        title = str(payload.get("title", item_id))
        verification = payload.get("verification", {})
        commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()
        checklist = "\n".join(f"- {command}" for command in commands) or "- (none specified)"
        repair_detail = payload.get("repair_detail")
        repair_note = (
            f"This item's verification is FAILING. Fix the failure below, on this "
            f"branch, without weakening the checks themselves:\n{repair_detail}\n\n"
            if isinstance(repair_detail, str) and repair_detail
            else ""
        )
        framing = f"{brief}\n" if brief else ""
        if previous:
            framing += (
                "## Why this item came back\n\nThe last attempt did not pass:\n"
                f"{previous[: BuildImplementHandler._PREVIOUS_FAILURE_CHARS]}\n\n"
                "Earlier work is on this branch. Deal with that reason; if nothing needs "
                "changing, say why it does not apply.\n\n"
            )
        return (
            f"Implement work item {item_id}: {title}\n\n"
            f"{framing}{repair_note}{house_rules}\nVerify your work with:\n{checklist}\n"
        )
