# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``build.verify`` handler (M6 task 6.5): the project's own gates,
acceptance-criterion coverage, and a diff review by an engine that must
differ from the implementer -- deliberately a separate job from a different
engine than the one that wrote the code (phase-protocols.md section 2.3).

Verification is not "the model says it's fine." In order:

1. The work item's own gate commands (``ruff``, ``mypy``, ``pytest``, ...
   from ``vibey.toml``/the decomposer's ``VerificationSpec``). A non-zero
   exit is a ``WORK`` failure, full stop -- mechanical, no judgment involved.
2. Acceptance-criterion coverage: the item's verification must actually
   name which criteria it checks. An item with no criteria_checked never
   silently passes.
3. Only then, a diff review by a rotated engine at LOW effort, judged by
   the same VerdictRendered.complete convention build.implement uses --
   and, like build.implement, a CapacityRejected from the reviewer outranks
   any completion claim in the same run: it is a capacity Defer, never a
   WORK failure, so the attempt is refunded and the reviewer's circuit
   opens rather than the same exhausted engine being handed the job again.

The rotation in step 3 is the default, not an absolute: a configured pool
with nobody else to review lets the implementer review its own diff, and
the waiver is written to the ledger as a decision (see
``VerifyIndependencePolicy``). See ``selection_inputs_for_job`` for why the
rule lives there and is merely consulted here.

On success, enqueues build.integrate (task 6.8), keyed to this verify job's
own id so a repair verify job (a fresh row, not a retry of this one) always
gets its own integrate job rather than colliding with a prior attempt's
idempotency key.

Every iteration also records its CDD distance and trajectory (ADR-0039, sub-doctrine 9.c): a
failed gate, a review that did not approve, and an approval each append one
``TrajectoryRecorded``. A run that judged nothing -- a capacity rejection, a reviewer past its
deadline or misconfigured, an item with no criteria -- records none.
"""

from __future__ import annotations

import shlex
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.models.verify_independence_policy import VerifyIndependencePolicy
from vibey.application.engine.models.verify_repair_policy import VerifyRepairPolicy
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.interfaces.build_checkpoint_interface import (
    BuildCheckpointInterface,
)
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.build_verify_handler_interface import (
    BuildVerifyHandlerInterface,
)
from vibey.application.engine.services.interfaces.checkout_services_interface import (
    CheckoutServicesInterface,
)
from vibey.application.engine.services.interfaces.checkout_setup_interface import (
    CheckoutSetupInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_spec_reader_interface import (
    DesignSpecReaderInterface,
)
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.application.engine.services.interfaces.verify_worktrees_interface import (
    VerifyWorktreesInterface,
)
from vibey.application.engine.services.run_outcome import RunOutcome
from vibey.application.engine.services.unstartable_gate import UnstartableGate
from vibey.application.engine.services.verify_standing import VerifyStanding
from vibey.domain.engine.models.cdd_scope import CddScope
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.cdd import Cdd
from vibey.domain.engine.services.cdd_distance import CddDistance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.gate_program import GateProgram
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.interfaces.trajectory_classifier_interface import (
    TrajectoryClassifierInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.repair_convergence import RepairConvergence


class BuildVerifyHandler(BuildVerifyHandlerInterface):
    @staticmethod
    def gate_output_tail(result: GateResult, *, limit: int = 1500) -> str:
        """Both streams, tail-capped. pytest and most runners print the actual
        failure to stdout while stderr carries only warnings -- caught live
        when a failing gate's last_error showed nothing but a deprecation
        warning and the real assertion failure was silently discarded."""
        parts: list[str] = []
        stderr = result.stderr.strip()
        stdout = result.stdout.strip()
        if stderr:
            parts.append(stderr[-limit:])
        if stdout:
            parts.append(f"[stdout] {stdout[-limit:]}")
        return "\n".join(parts) or "(no output)"

    @staticmethod
    def granted_limit(answer: Mapping[str, object], key: str) -> int | None:
        """A human's limit-grant from an answered exhausted gate:
        ``--raw '{"<key>": 6}'`` or the positional-pair form ``<key>=6``.
        Without this contract an exhausted park was a dead end -- answering
        un-parked the job, the bound re-tripped, and it parked again forever
        unless the human fixed the underlying state by hand."""
        sources: list[Mapping[str, object]] = [answer]
        nested = answer.get("answers")
        if isinstance(nested, Mapping):
            sources.append(nested)
        for source in sources:
            raw = source.get(key)
            if isinstance(raw, bool):
                continue
            if isinstance(raw, int):
                return raw
            if isinstance(raw, str) and raw.isdigit():
                return int(raw)
        return None

    @staticmethod
    def granted_max_rounds(answer: Mapping[str, object]) -> int | None:
        """The exhausted-repair gates' grant key (see granted_limit)."""
        return BuildVerifyHandler.granted_limit(answer, "max_rounds")

    @staticmethod
    def granted_amount(answer: Mapping[str, object], key: str) -> float | None:
        """Like granted_limit, for fractional grants (budget dollars)."""
        sources: list[Mapping[str, object]] = [answer]
        nested = answer.get("answers")
        if isinstance(nested, Mapping):
            sources.append(nested)
        for source in sources:
            raw = source.get(key)
            if isinstance(raw, bool):
                continue
            if isinstance(raw, int | float):
                return float(raw)
            if isinstance(raw, str):
                try:
                    return float(raw)
                except ValueError:
                    continue
        return None

    def __init__(
        self,
        *,
        worktrees: VerifyWorktreesInterface,
        gates: GateRunnerInterface,
        reviewer: EngineAdapterInterface,
        ledger: BuildLedgerInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        capacity_backoff: timedelta = timedelta(minutes=5),
        repair: VerifyRepairPolicy | None = None,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        independence: VerifyIndependencePolicy | None = None,
        tracer: TelemetryTracerInterface | None = None,
        measurements: MeasurementPortInterface | None = None,
        isolation: IsolationLevel = IsolationLevel.WORKTREE,
        run_deadline: timedelta | None = None,
        trajectories: TrajectoryClassifierInterface = Cdd.trajectories(),
        checkpoint: BuildCheckpointInterface | None = None,
        declared: DeclaredRunner = DeclaredRunner(),
        setup: CheckoutSetupInterface | None = None,
        services: CheckoutServicesInterface | None = None,
        specs: DesignSpecReaderInterface | None = None,
    ) -> None:
        self._specs = specs
        self._services = services
        self._declared = declared
        self._setup = setup
        self._trajectories = trajectories
        self._checkpoint = checkpoint
        self._correlation = correlation
        self._worktrees = worktrees
        self._gates = gates
        self._reviewer = reviewer
        self._ledger = ledger
        self._jobs = jobs
        # Required, not borrowed from `repair`/`independence`: both policies
        # are optional, and a capacity rejection must defer whether or not
        # either is wired (build.implement takes its clock the same way).
        self._clock = clock
        # The same wait a failing verify takes for its repair, so a redelivery defers
        # to the time the first delivery did.
        self._standing = (
            VerifyStanding(jobs, clock)
            if repair is None
            else VerifyStanding(jobs, repair.clock, repair.backoff)
        )
        self._capacity_backoff = capacity_backoff
        self._repair = repair
        self._independence = independence
        self._tracer = tracer
        self._measurements = measurements
        self._isolation = isolation
        self._run_deadline = run_deadline

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "build.verify":
            return Failure(FailureClass.VIBEY, "expected build.verify job")
        if job.work_item_id is None:
            return Failure(FailureClass.VIBEY, "build.verify job is missing work_item_id")
        standing = await self._standing.outcome(job)
        if standing is not None:
            return standing

        implementer = job.requirement.get("implementer_engine_id")
        independent = True
        waiver: VerifyIndependencePolicy | None = None
        if implementer is not None and implementer == self._reviewer.descriptor.engine_id.value:
            # Selection has already decided whether independence could be
            # honored at all; ask it rather than re-deriving the rule here.
            # Two copies of it disagreeing is the actual defect: on a
            # one-engine pool selection produced an empty eligible set and
            # deferred forever while this check hard-failed, so BUILD
            # stalled with no park and nothing in the ledger.
            policy = self._independence
            if (
                policy is None
                or not EngineSelection.selection_inputs_for_job(
                    job, pool=policy.pool
                ).independence_waived
            ):
                return Failure(FailureClass.VIBEY, "verifier must differ from the implementer")
            independent = False
            # The ledger entry waits for the success path below. Written
            # here it would assert "this item was verified by its own
            # implementer" before a single gate had run -- and the ledger is
            # append-only, so a failing gate or a rejected diff review would
            # leave a false statement that nothing can ever delete.
            waiver = policy

        worktree = self._worktrees.path_for(job.work_item_id)
        verification = job.payload.get("verification", {})
        commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()

        criteria_checked = (
            verification.get("criteria_checked", ()) if isinstance(verification, Mapping) else ()
        )
        n_criteria = len(criteria_checked)

        if (
            commands
            and self._services is not None
            and (failed := await self._services.ensure(worktree))
        ):
            return Park(
                UnstartableGate().services_request(str(worktree), failed.stderr or failed.stdout)
            )

        for command in commands:
            runner = DeclaredRunnerRules().runner_for(self._declared, str(command))
            directory = worktree / runner.working_directory
            result = await self._run_gate(str(command), directory, runner)
            if not result.started and not GateProgram.made_by_the_work(
                result.program, str(worktree), str(directory)
            ):
                # Nothing was tested: not a work failure, and nothing a repair can fix.
                return Park(
                    UnstartableGate().request(
                        (
                            UnstartedCommand(
                                subject=f"work item {job.work_item_id!r}",
                                command=str(command),
                                program=result.program,
                                directory=str(directory),
                                reason=result.stderr,
                            ),
                        )
                    )
                )
            if result.returncode != 0:
                detail = f"gate failed: {command}: {BuildVerifyHandler.gate_output_tail(result)}"
                if n_criteria:
                    # Checks after this one did not run, so they add nothing; every
                    # criterion is still counted as unverified.
                    await self._record_trajectory(
                        job,
                        job.work_item_id,
                        CddDistance(
                            n_criteria, 1, await self._open_blockers(job, job.work_item_id), None
                        ),
                    )
                if self._repair is None:
                    return Failure(FailureClass.WORK, detail)
                return await self._repair_or_park(job, job.work_item_id, detail, self._repair)

        if not criteria_checked:
            return Failure(
                FailureClass.WORK,
                f"work item {job.work_item_id!r} has no acceptance criteria checked "
                "by its verification",
            )

        diff, outside = await self._review_subject(job, worktree)

        spec = (
            await self._specs.load(job.project_id, job.cycle) if self._specs is not None else None
        )
        brief = BuildVerifyHandler._task_brief(
            spec, criteria_checked, bool(job.payload.get("self_checked"))
        )

        before = await self._untracked(worktree)
        handle = await self._reviewer.start(
            RunSpec(
                run_id=uuid4(),
                worktree_path=worktree,
                prompt=BuildVerifyHandler._render_review_prompt(
                    job.work_item_id, criteria_checked, diff, outside, commands, brief
                ),
                effort=Effort.LOW,
                isolation=self._isolation,
                supersede_key=str(job.id),
                attempt=job.attempts,
            )
        )
        run_outcome = await RunOutcome.run_and_record(
            self._reviewer,
            self._ledger,
            job=job,
            handle=handle,
            correlation=self._correlation,
            tracer=self._tracer,
            deadline=self._run_deadline,
            measurements=self._measurements,
            clock=self._clock,
        )
        await self._discard_scratch(worktree, before)

        if run_outcome.capacity_rejected:
            # A capacity rejection always outranks a completion claim
            # (CLAUDE.md non-negotiable), and it is checked before anything
            # the success path writes: the reviewer never finished, so no
            # repair finding is resolved and no independence waiver lands
            # in the append-only ledger. A Defer refunds the attempt (a WORK
            # failure nacks and burns it), and `capacity=True` is what makes
            # RotationRecordingHandler open the reviewer's circuit so the
            # retry rotates -- as a WORK failure the whole retry ladder was
            # spent on the very engine that had just said it was out.
            engine_id = self._reviewer.descriptor.engine_id.value
            return Defer(
                retry_at=self._clock.now() + self._capacity_backoff,
                detail=f"engine {engine_id} reported capacity rejection during the diff review",
                capacity=True,
                capacity_state=run_outcome.capacity_state,
            )
        exceeded = run_outcome.deadline_detail(self._reviewer.descriptor)
        if exceeded is not None:
            return Failure(FailureClass.ENGINE, exceeded)
        if not run_outcome.complete:
            # A reviewer whose backend could not serve the review never judged the
            # diff: park for the fix rather than record a rejection (exit 78).
            misconfigured = run_outcome.misconfiguration_gate(
                self._reviewer.descriptor, job.work_item_id
            )
            if misconfigured is not None:
                return Park(misconfigured)
            await self._record_trajectory(
                job,
                job.work_item_id,
                CddDistance(n_criteria, 0, await self._open_blockers(job, job.work_item_id), None),
            )
            if run_outcome.exit_code is None:
                return Failure(FailureClass.WORK, "diff review did not approve this work item")
            return Failure(
                self._reviewer.attribute(run_outcome.exit_code, run_outcome.diagnostic_tail),
                f"diff review did not approve this work item (exit code {run_outcome.exit_code})",
            )

        if self._repair is not None:
            # A passing verify closes its own earlier repair findings, or
            # they stay open in the ledger and poison review.triage into a
            # needless loop-back long after the code was fixed.
            await self._resolve_open_findings(job, job.work_item_id, self._repair)
        # Without a repair policy nothing counts findings, so "no blockers" stays unknown.
        await self._record_trajectory(
            job,
            job.work_item_id,
            CddDistance(0, 0, None if self._repair is None else 0, None),
        )

        if waiver is not None:
            # Only here is the claim true: every gate passed and the diff
            # review approved. Once per *successful* verify rather than once
            # per attempt -- an attempt that fails writes nothing at all.
            await self._record_independence_waiver(job, job.work_item_id, waiver)

        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.integrate",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "build.integrate", str(job.id)
                ),
                work_item_id=job.work_item_id,
                payload=job.payload,
                depends_on=(job.id,),
            )
        )
        return Success(
            {
                "work_item_id": job.work_item_id,
                "gates_run": len(commands),
                # Always present, both ways round: a reader of the job
                # result never has to know the waiver exists to notice
                # that a review was not independent.
                "independent_review": independent,
            }
        )

    async def _run_gate(self, command: str, directory: Path, runner: DeclaredRunner) -> GateResult:
        """One gate, where the project says its tests run. A declared directory the work was
        to create and did not is a failing gate, not a program the operator must install."""
        if runner.working_directory and not directory.is_dir():
            return GateResult(
                1,
                "",
                f"gates.working_directory {runner.working_directory!r} does not exist",
            )
        setup = self._setup if runner.setup else None
        if setup is not None and (failed := await setup.ensure(directory, runner.setup)):
            return failed
        return await self._gates.run(tuple(shlex.split(command)), cwd=directory)

    async def _open_blockers(self, job: JobRecord, item_id: str) -> int | None:
        """This item's open verify findings, less any this job raised (that finding records
        the very failure being measured); `None` when nothing tracks findings."""
        if self._repair is None:
            return None
        _, open_findings, _, own = await self._verify_findings(job, item_id, self._repair)
        return len([finding_id for finding_id in open_findings if finding_id not in own])

    async def _last_trajectory(
        self, job: JobRecord, item_id: str
    ) -> tuple[UUID | None, CddDistance | None]:
        """The job and distance of the last recorded iteration of this item in this cycle,
        read forward-compatibly: an unreadable distance is unknown, never an error."""
        last: tuple[UUID | None, CddDistance | None] = (None, None)
        if self._repair is None:
            return last
        for event in await self._repair.ledger_reader.all_for_project(job.project_id):
            if (
                not event.interpretable
                or event.cycle != job.cycle
                or event.kind is not EventKind.TRAJECTORY_RECORDED
                or event.payload.get("work_item_id") != item_id
            ):
                continue
            distance = event.payload.get("distance")
            last = (
                event.job_id,
                CddDistance.from_payload(distance) if isinstance(distance, Mapping) else None,
            )
        return last

    async def _record_trajectory(self, job: JobRecord, item_id: str, current: CddDistance) -> None:
        """Append this iteration's distance and which way it moved. The same job measuring
        the same distance again (a redelivery, or a re-check while its repair is still in
        flight) is not another iteration and appends nothing."""
        last_job, previous = await self._last_trajectory(job, item_id)
        if last_job == job.id and previous == current:
            return
        trajectory = self._trajectories.classify(previous, current)
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=None,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.TRAJECTORY_RECORDED.value,
                at=self._clock.now(),
                payload={
                    "work_item_id": item_id,
                    "scope": CddScope.ITEM.value,
                    "distance": current.to_payload(),
                    "known_total": current.known_total,
                    "unknowns": current.unknowns,
                    "previous": previous.to_payload() if previous is not None else None,
                    "trajectory": trajectory.value,
                },
            ),
        )

    async def _record_independence_waiver(
        self, job: JobRecord, item_id: str, policy: VerifyIndependencePolicy
    ) -> None:
        """Put the weakened independence in the ledger as a decision.

        A decision, not a finding: nothing is wrong with the work, a rule
        was consciously relaxed, and decisions are what the handoff brief
        and ``vibey ledger`` carry forward to whoever reads this project
        next. The id is derived from the work item rather than minted, so a
        replayed verify job restates the same decision instead of growing a
        new one per attempt.

        Called only from the success path. The entry says the item *was*
        verified, and the ledger is append-only: writing it before the gates
        ran would make a failing verify leave behind an uncorrectable lie.
        """
        engine = self._reviewer.descriptor.engine_id.value
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=self._reviewer.descriptor.engine_id,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.DECISION_RECORDED.value,
                at=policy.clock.now(),
                payload={
                    "decision_id": f"d_verify_independence_{item_id}",
                    "title": (
                        f"work item {item_id!r} was verified by its own implementer ({engine})"
                    ),
                    "choice": f"{engine} reviewed the diff it wrote; the review was NOT independent",
                    "rationale": (
                        "the configured engine pool has no other engine able to "
                        "review this item, so the phase-protocols 2.3 independence "
                        "rule was waived rather than stalling BUILD forever"
                    ),
                    "alternatives": [
                        "park for a human",
                        "configure a second engine and re-verify",
                    ],
                    "independent_review": False,
                    "work_item_id": item_id,
                    "pool": sorted(engine_id.value for engine_id in policy.pool),
                },
            ),
        )

    async def _verify_findings(
        self, job: JobRecord, item_id: str, repair: VerifyRepairPolicy
    ) -> tuple[list[str], list[str], list[tuple[datetime, str]], set[str]]:
        """(all f_verify finding ids for this item+cycle, the open subset, when each was
        raised with the failure it recorded, oldest first, and those this job raised)."""
        prefix = f"f_verify_{item_id}_"
        raised: list[str] = []
        history: list[tuple[datetime, str]] = []
        resolved: set[str] = set()
        raised_by_this_job: set[str] = set()
        for event in await repair.ledger_reader.all_for_project(job.project_id):
            if not event.interpretable or event.cycle != job.cycle:
                continue
            finding_id = str(event.payload.get("finding_id", ""))
            if not finding_id.startswith(prefix):
                continue
            if event.kind is EventKind.FINDING_RAISED:
                raised.append(finding_id)
                if event.job_id == job.id:
                    raised_by_this_job.add(finding_id)
                history.append((event.produced_at, str(event.payload.get("text", ""))))
            elif event.kind is EventKind.FINDING_RESOLVED:
                resolved.add(finding_id)
        return (
            raised,
            [finding_id for finding_id in raised if finding_id not in resolved],
            history,
            raised_by_this_job,
        )

    async def _repair_or_park(
        self, job: JobRecord, item_id: str, detail: str, repair: VerifyRepairPolicy
    ) -> Queue.Outcome:
        raised, open_findings, history, own = await self._verify_findings(job, item_id, repair)
        retry_at = repair.clock.now() + repair.backoff

        if open_findings:
            # A repair for this item is already in flight; raising another
            # would double-spend an engine session on the same failure. This job's own
            # finding may have outlived a worker that died before it enqueued the
            # repair (#1890): the enqueue is idempotent by finding, so ask again.
            for finding_id in open_findings:
                if finding_id in own:
                    await self._enqueue_repair(job, item_id, finding_id, detail)
            return Defer(
                retry_at=retry_at,
                detail=f"verify gates failing for {item_id!r}; repair in flight",
            )
        allowed = repair.max_rounds
        gate = await repair.gates.latest_for_job(job.id) if repair.gates is not None else None
        if gate is not None and gate.answer is not None:
            granted = BuildVerifyHandler.granted_max_rounds(gate.answer)
            if granted is not None and granted > allowed:
                allowed = granted
        # A person's answer is a fresh start: only what was raised after it counts.
        earlier = RepairConvergence.failures_since(
            history, gate.answered_at if gate is not None else None
        )
        if RepairConvergence.is_not_converging(earlier, detail):
            return Park(
                HumanGateRequest(
                    kind=RepairConvergence.REPAIR_NOT_CONVERGING_GATE_KIND,
                    prompt=RepairConvergence.not_converging_prompt(
                        item_id,
                        "verification",
                        RepairConvergence.IDENTICAL_FAILURES_BEFORE_PARKING,
                        detail,
                    ),
                )
            )
        if len(raised) >= allowed:
            return Park(
                HumanGateRequest(
                    kind="verify_repair_exhausted",
                    prompt=(
                        f"work item {item_id!r} failed verification after "
                        f"{len(raised)} repair rounds; latest: {detail[:500]}. "
                        "Grant more repair rounds by answering "
                        f"--raw '{{\"max_rounds\": {len(raised) + 3}}}', or fix the "
                        "branch by hand and answer anything to retry."
                    ),
                )
            )

        finding_id = f"f_verify_{item_id}_{uuid4().hex[:8]}"
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=None,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.FINDING_RAISED.value,
                at=repair.clock.now(),
                payload={
                    "finding_id": finding_id,
                    "severity": Severity.HIGH.value,
                    "text": detail,
                },
            ),
        )
        await self._enqueue_repair(job, item_id, finding_id, detail)
        return Defer(
            retry_at=retry_at,
            detail=f"verify gates failed for {item_id!r}; repair {finding_id} enqueued",
        )

    async def _enqueue_repair(
        self, job: JobRecord, item_id: str, finding_id: str, detail: str
    ) -> None:
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "build.implement", f"verify-repair-{finding_id}"
                ),
                work_item_id=item_id,
                payload={
                    **job.payload,
                    "repair_finding_id": finding_id,
                    "repair_detail": detail[:2000],
                },
            )
        )

    async def _resolve_open_findings(
        self, job: JobRecord, item_id: str, repair: VerifyRepairPolicy
    ) -> None:
        _, open_findings, _, _ = await self._verify_findings(job, item_id, repair)
        for finding_id in open_findings:
            await self._ledger.record(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                engine_id=None,
                correlation_id=self._correlation.for_project(job.project_id).value,
                event=EngineEvent(
                    kind=EventKind.FINDING_RESOLVED.value,
                    at=repair.clock.now(),
                    payload={
                        "finding_id": finding_id,
                        "resolution": "verification now passes for this work item",
                    },
                ),
            )

    async def _review_subject(self, job: JobRecord, worktree: Path) -> tuple[str, tuple[str, ...]]:
        """The diff the reviewer judges, and the changed files the item did not declare.
        The engine's work is committed by now, so the diff is the branch against its base;
        without a recorded base, what is left uncommitted."""
        if self._checkpoint is not None:
            diff = await self._checkpoint.diff(worktree)
            if diff is not None:
                hints = job.payload.get("files_touched_hint", ())
                declared = (
                    [str(hint).rstrip("/") for hint in hints]
                    if isinstance(hints, (list, tuple))
                    else []
                )
                outside = tuple(
                    path
                    for path in await self._checkpoint.changes(worktree) or ()
                    if declared and not any(path == d or path.startswith(f"{d}/") for d in declared)
                )
                return diff, outside
        return (await self._gates.run(("git", "diff", "HEAD"), cwd=worktree)).stdout, ()

    async def _untracked(self, worktree: Path) -> tuple[str, ...]:
        if self._checkpoint is None:
            return ()
        return await self._checkpoint.untracked(worktree)

    async def _discard_scratch(self, worktree: Path, before: Sequence[str]) -> None:
        """Removes what appeared while the reviewer ran. The engines' own state stays."""
        if self._checkpoint is None:
            return
        scratch = tuple(
            path
            for path in await self._checkpoint.untracked(worktree)
            if path not in before and path.split("/", 1)[0] not in BuildVerifyHandler._STATE_DIRS
        )
        if scratch:
            await self._checkpoint.discard(worktree, scratch)

    _STATE_DIRS = (".vibey", ".claudeloop", ".codexloop", ".qwenloop")

    @staticmethod
    def _review_rules(passed: Sequence[object]) -> str:
        ran = ", ".join(f"`{command}`" for command in passed)
        checks = (
            f"These checks already ran and passed: {ran}. Do not run them again.\n" if ran else ""
        )
        return (
            f"{checks}Judge the diff. Do not start background commands, give any command you "
            "run a time limit of two minutes, and do not create or change files.\n\n"
        )

    _MAX_TASK_CHARS = 4_000

    @staticmethod
    def _task_brief(
        spec: DesignSpec | None, criteria_checked: Iterable[object], self_checked: bool
    ) -> str:
        """The task and criteria in words: an id such as `AC-1` alone tells a reviewer
        nothing about what was asked."""
        if spec is None:
            return ""
        claimed = {str(each) for each in criteria_checked}
        lines = [f"The task:\n{spec.objective[: BuildVerifyHandler._MAX_TASK_CHARS]}", ""]
        lines += [
            f"- {c.criterion_id}: {c.then}. Measured by: {c.fit}"
            for c in spec.criteria
            if c.criterion_id in claimed
        ]
        if self_checked:
            lines.append(
                "The verification command was chosen or written for this task, not given by a "
                "person: reject the work unless a test in the diff would fail without the change."
            )
        return "\n".join(lines) + "\n\n"

    @staticmethod
    def _render_review_prompt(
        item_id: str,
        criteria_checked: Iterable[object],
        diff: str,
        outside: Sequence[str] = (),
        passed: Sequence[object] = (),
        brief: str = "",
    ) -> str:
        items = list(criteria_checked)
        criteria = ", ".join(str(c) for c in items) if items else "(none)"
        undeclared = (
            f"Changed files this item did not declare: {', '.join(outside)}\n\n" if outside else ""
        )
        return (
            f"Review work item {item_id} against acceptance criteria: {criteria}\n\n"
            f"{brief}"
            f"{BuildVerifyHandler._review_rules(passed)}{undeclared}Diff:\n{diff or '(no diff)'}\n"
        )
