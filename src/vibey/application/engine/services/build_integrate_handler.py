# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``build.integrate`` handler (M6 task 6.8): merges one verified
work item's branch into the shared integration branch, runs the full gate
suite against the merged result, and never rolls back the whole phase for
one bad item -- a merge conflict or a post-merge gate failure produces a
``FindingRaised`` event and a targeted repair ``build.implement`` job based
on the integration branch's current head, not a rollback of everything
(phase-protocols.md section 2.4).

Concurrency: concurrent ``build.integrate`` jobs for the same
(project, cycle) are serialized through the optional ``lock``
(IntegrationLock -- a Postgres advisory lock in production). Contention
defers the job for a short retry instead of blocking the worker; the lock
is released in a ``finally`` so a crashed merge can never wedge the
branch for every other worker.
"""

import contextlib
import shlex
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.application.engine.services.interfaces.build_integrate_handler_interface import (
    BuildIntegrateHandlerInterface,
)
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.checkout_services_interface import (
    CheckoutServicesInterface,
)
from vibey.application.engine.services.interfaces.checkout_setup_interface import (
    CheckoutSetupInterface,
)
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.integration_branch_interface import (
    IntegrationBranchInterface,
)
from vibey.application.engine.services.interfaces.integration_lock_interface import (
    IntegrationLockInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_reader_interface import (
    LedgerReaderInterface,
)
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.application.engine.services.interfaces.retired_worktrees_interface import (
    RetiredWorktreesInterface,
)
from vibey.application.engine.services.unstartable_gate import UnstartableGate
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.models.gate_run import GateRun
from vibey.domain.engine.models.item_evidence import ItemEvidence
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.gate_program import GateProgram
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.repair_convergence import RepairConvergence
from vibey.domain.engine.services.worktree_naming import WorktreeNaming


class BuildIntegrateHandler(BuildIntegrateHandlerInterface):
    def __init__(
        self,
        *,
        integration: IntegrationBranchInterface,
        gates: GateRunnerInterface,
        ledger: BuildLedgerInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        projects: ProjectTransitionerInterface | None = None,
        lock: IntegrationLockInterface | None = None,
        lock_backoff: timedelta = timedelta(seconds=30),
        ledger_reader: LedgerReaderInterface,
        max_repair_rounds: int = 3,
        rerun_failed: bool = True,
        repair_backoff: timedelta = timedelta(minutes=10),
        human_gates: HumanGateRepositoryInterface | None = None,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        worktrees: RetiredWorktreesInterface | None = None,
        declared: DeclaredRunner = DeclaredRunner(),
        setup: CheckoutSetupInterface | None = None,
        services: CheckoutServicesInterface | None = None,
    ) -> None:
        self._services = services
        self._declared = declared
        self._setup = setup
        self._correlation = correlation
        self._integration = integration
        self._gates = gates
        self._ledger = ledger
        self._jobs = jobs
        self._clock = clock
        self._projects = projects
        self._lock = lock
        self._lock_backoff = lock_backoff
        self._ledger_reader = ledger_reader
        self._max_repair_rounds = max_repair_rounds
        self._rerun_failed = rerun_failed
        self._repair_backoff = repair_backoff
        self._human_gates = human_gates
        self._worktrees = worktrees

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "build.integrate":
            return Failure(FailureClass.VIBEY, "expected build.integrate job")
        if job.work_item_id is None:
            return Failure(FailureClass.VIBEY, "build.integrate job is missing work_item_id")

        if self._lock is None:
            return await self._integrate(job, job.work_item_id)
        if not await self._lock.try_acquire(job.project_id, job.cycle):
            return Defer(
                retry_at=self._clock.now() + self._lock_backoff,
                detail=(f"integration branch for cycle {job.cycle} is held by another worker"),
            )
        try:
            return await self._integrate(job, job.work_item_id)
        finally:
            await self._lock.release(job.project_id, job.cycle)

    async def _integrate(self, job: JobRecord, work_item_id: str) -> Queue.Outcome:
        try:
            return await self._integrate_owned(job, work_item_id)
        except ForeignBranchRefused as refused:
            # Neither the integration branch nor the item's can be proved this project's.
            # No retry changes whose a branch is, so a person decides, now (ADR-0008).
            return Park(HumanGateRequest(kind=Job.FOREIGN_BRANCH_GATE_KIND, prompt=str(refused)))

    async def _still_judged(self, job: JobRecord, work_item_id: str) -> bool:
        """Whether a build or a verification of this item has yet to finish. A repair
        queues both while this job waits to retry: merging then would integrate work no
        verification passed, and remove the checkout that verification runs in."""
        done = (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)
        for kind in ("build.implement", "build.verify"):
            for other in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind=kind
            ):
                if other.work_item_id == work_item_id and other.state not in done:
                    return True
        return False

    async def _integrate_owned(self, job: JobRecord, work_item_id: str) -> Queue.Outcome:
        if await self._still_judged(job, work_item_id):
            return Defer(
                retry_at=self._clock.now() + self._repair_backoff,
                detail=f"{work_item_id!r} is still being built or verified",
                waiting=True,
            )
        merge = await self._integration.merge_item(work_item_id)
        if not merge.ok:
            detail = f"merge conflict integrating {job.work_item_id!r}: {merge.detail}"
            return await self._fail_or_repair(job, work_item_id, detail, merge_conflict=True)

        integration_path = await self._integration.ensure()
        verification = job.payload.get("verification", {})
        commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()
        if (
            commands
            and self._services is not None
            and (failed := await self._services.ensure(integration_path))
        ):
            await self._integration.undo_merge(work_item_id)
            return Park(
                UnstartableGate().services_request(
                    str(integration_path), failed.stderr or failed.stdout
                )
            )
        stopped = await self._reconcile(job, work_item_id, integration_path)
        if stopped is not None:
            return stopped

        runs: list[GateRun] = []
        for command in commands:
            runner = DeclaredRunnerRules().runner_for(self._declared, str(command))
            directory = integration_path / runner.working_directory
            if runner.working_directory and not directory.is_dir():
                missing = runner.working_directory
                await self._integration.undo_merge(work_item_id)
                return await self._fail_or_repair(
                    job,
                    work_item_id,
                    f"gate failed after merging {job.work_item_id!r}: "
                    f"gates.working_directory {missing!r} does not exist",
                    merge_conflict=False,
                )
            result = None
            flaked = ""
            if self._setup is not None and runner.setup:
                result = await self._setup.ensure(directory, runner.setup)
            if result is None:
                argv = tuple(shlex.split(str(command)))
                result = await self._gates.run(argv, cwd=directory)
                # Not a timeout: running a hung suite again only doubles the wait.
                if self._rerun_failed and result.started and result.returncode not in (0, 124):
                    again = await self._gates.run(argv, cwd=directory)
                    if again.returncode == 0:
                        flaked = (
                            "flaky: failed once, passed on a re-run. The failure was:\n"
                            f"{BuildVerifyHandler.gate_output_tail(result)}\n"
                        )
                    result = again
            if not result.started and not GateProgram.made_by_the_work(
                result.program, str(integration_path), str(directory)
            ):
                await self._integration.undo_merge(work_item_id)
                return self._unstarted(work_item_id, str(command), directory, result)
            if result.returncode != 0:
                detail = (
                    f"gate failed after merging {job.work_item_id!r}: {command}: "
                    f"{BuildVerifyHandler.gate_output_tail(result)}"
                )
                return await self._reject(job, work_item_id, str(command), directory, detail)
            output = flaked + BuildVerifyHandler.gate_output_tail(result)
            runs.append(GateRun(str(command), result.returncode, output))

        # REVIEW's evidence is what these gates did, recorded before REVIEW can be
        # entered so review.demo never runs ahead of it. An item with no commands is
        # recorded too -- unmeasured, which REVIEW must be able to see (sub-doctrine 10.f).
        await self._record_gate_evidence(job, ItemEvidence(work_item_id, tuple(runs)))

        # A successful integrate closes its own earlier merge/gate findings, or they
        # stay open in the ledger and poison review.triage into a needless loop-back
        # long after the conflict was repaired -- caught live: 39 stale conflict
        # findings sent an accepted review straight back to BUILD.
        await self._resolve_own_findings(job, work_item_id)

        await self._maybe_enter_review(job)
        return Success(
            {"work_item_id": job.work_item_id, **await self._retire_worktree(work_item_id)}
        )

    async def _reconcile(
        self, job: JobRecord, work_item_id: str, integration_path: Path
    ) -> Queue.Outcome | None:
        """`gates.reconcile`: repair what only the merged tree can get wrong (two migration
        heads, say) once, here, before the checks see it. None when there is nothing to stop for."""
        if not self._declared.reconcile:
            return None
        directory = integration_path / self._declared.working_directory
        before = await self._integration.changes()
        for command in self._declared.reconcile:
            result = None
            if self._setup is not None and self._declared.setup:
                result = await self._setup.ensure(directory, self._declared.setup)
            if result is None:
                result = await self._gates.run(tuple(shlex.split(command)), cwd=directory)
            if result.returncode != 0:
                await self._integration.undo_merge(work_item_id)
                if not result.started:
                    return self._unstarted(work_item_id, command, directory, result)
                return await self._fail_or_repair(
                    job,
                    work_item_id,
                    f"gates.reconcile failed after merging {work_item_id!r}: {command}: "
                    f"{BuildVerifyHandler.gate_output_tail(result)}",
                    merge_conflict=False,
                )
        await self._integration.absorb(work_item_id, before)
        return None

    def _unstarted(
        self, work_item_id: str, command: str, directory: Path, result: GateResult
    ) -> Queue.Outcome:
        return Park(
            UnstartableGate().request(
                (
                    UnstartedCommand(
                        subject=f"work item {work_item_id!r}",
                        command=command,
                        program=result.program,
                        directory=str(directory),
                        reason=result.stderr,
                    ),
                )
            )
        )

    async def _reject(
        self, job: JobRecord, work_item_id: str, command: str, directory: Path, detail: str
    ) -> Queue.Outcome:
        """Undo the merge, then find out whether the failure was there without it. Only a
        command that has passed on this branch can say so: one that never has may be the
        item's own check, which fails on the base because the item is not there."""
        await self._integration.undo_merge(work_item_id)
        events = await self._ledger_reader.all_for_project(job.project_id)
        passed_for = self._passed_for(events, job.cycle, command, excluding=work_item_id)
        if not passed_for or (
            await self._gates.run(tuple(shlex.split(command)), cwd=directory)
        ).returncode in (0, 124):
            return await self._fail_or_repair(job, work_item_id, detail, merge_conflict=False)
        marker = f"already fails `{command}` without this item"
        if owner := self._repairing(events, job.cycle, marker, excluding=work_item_id):
            return Defer(
                retry_at=self._clock.now() + self._repair_backoff,
                detail=f"the integration branch {marker}; {owner!r} is repairing it",
            )
        return await self._fail_or_repair(
            job,
            work_item_id,
            f"the integration branch {marker}; it last passed when "
            f"{', '.join(passed_for)} integrated. {detail}",
            merge_conflict=False,
        )

    @staticmethod
    def _passed_for(
        events: Sequence[LedgerEvent], cycle: int, command: str, *, excluding: str
    ) -> list[str]:
        found: list[str] = []
        for event in events:
            if event.kind is not EventKind.ARTIFACT_PRODUCED or event.cycle != cycle:
                continue
            item = ItemEvidence.from_payload(event.payload) if event.interpretable else None
            if item is None or item.work_item_id == excluding:
                continue
            if any(run.command == command and run.returncode == 0 for run in item.runs):
                found.append(item.work_item_id)
        return list(dict.fromkeys(found))

    @staticmethod
    def _repairing(
        events: Sequence[LedgerEvent], cycle: int, marker: str, *, excluding: str
    ) -> str:
        """The other item whose repair of this broken base is still open, or ""."""
        opened: dict[str, str] = {}
        for event in events:
            if not event.interpretable or event.cycle != cycle:
                continue
            finding = str(event.payload.get("finding_id", ""))
            if not finding.startswith("f_integrate_"):
                continue
            if event.kind is EventKind.FINDING_RESOLVED:
                opened.pop(finding, None)
            elif event.kind is EventKind.FINDING_RAISED and marker in str(
                event.payload.get("text", "")
            ):
                item = finding.removeprefix("f_integrate_").rsplit("_", 1)[0]
                if item != excluding:
                    opened[finding] = item
        return next(iter(opened.values()), "")

    async def _retire_worktree(self, work_item_id: str) -> dict[str, object]:
        """Remove the item's checkout now that its branch is integrated: every work item
        used to keep a full checkout for good, and disk grew without bound. The branch
        stays. A removal that fails never fails the integration -- that would send clean
        work round the retry ladder over housekeeping -- but it is not silent either: the
        job's result says so, and a later integrate or a person can retry it."""
        if self._worktrees is None:
            return {}
        report: dict[str, object] = {}
        # Its services go first: the command may need the checkout's own files.
        if self._services is not None and (
            failed := await self._services.release(self._worktrees.path_for(work_item_id))
        ):
            report["services_error"] = (failed.stderr or failed.stdout)[:500]
        try:
            await self._worktrees.remove(work_item_id)
        except Exception as exc:  # noqa: BLE001 - reported in the result, never swallowed
            return {**report, "worktree_removed": False, "worktree_error": str(exc)[:500]}
        return {**report, "worktree_removed": True}

    async def _record_gate_evidence(self, job: JobRecord, item: ItemEvidence) -> None:
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=None,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.ARTIFACT_PRODUCED.value,
                at=self._clock.now(),
                payload=item.to_payload(cycle=job.cycle),
            ),
        )

    async def _resolve_own_findings(self, job: JobRecord, work_item_id: str) -> None:
        prefix = f"f_integrate_{work_item_id}_"
        raised: list[str] = []
        resolved: set[str] = set()
        for event in await self._ledger_reader.all_for_project(job.project_id):
            if not event.interpretable or event.cycle != job.cycle:
                continue
            finding_id = str(event.payload.get("finding_id", ""))
            if not finding_id.startswith(prefix):
                continue
            if event.kind is EventKind.FINDING_RAISED:
                raised.append(finding_id)
            elif event.kind is EventKind.FINDING_RESOLVED:
                resolved.add(finding_id)
        for finding_id in raised:
            if finding_id in resolved:
                continue
            await self._ledger.record(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                engine_id=None,
                correlation_id=self._correlation.for_project(job.project_id).value,
                event=EngineEvent(
                    kind=EventKind.FINDING_RESOLVED.value,
                    at=self._clock.now(),
                    payload={
                        "finding_id": finding_id,
                        "resolution": "the work item now integrates cleanly",
                    },
                ),
            )

    async def _maybe_enter_review(self, job: JobRecord) -> None:
        """The BUILD -> REVIEW bridge: when this integrate is the cycle's
        last unsettled BUILD job, transition the phase and enqueue the
        review.demo entry. Both operations tolerate replay: the enqueue is
        idempotent by key, and a CAS miss on the transition means another
        worker (or a replayed self) already won -- that is success, not an
        error, or replays would poison the job."""
        if self._projects is None:
            return
        remaining = await self._jobs.count_unsettled(
            job.project_id, cycle=job.cycle, phase=Phase.BUILD, exclude=job.id
        )
        if remaining != 0:
            return
        # A CAS miss (ValueError) means a replay or another worker already
        # moved the phase on -- swallowing it keeps replays idempotent.
        with contextlib.suppress(ValueError):
            await self._projects.transition(job.project_id, expected=Phase.BUILD, to=Phase.REVIEW)
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.REVIEW,
                kind="review.demo",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "review.demo", "entry"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )

    async def _fail_or_repair(
        self, job: JobRecord, work_item_id: str, detail: str, *, merge_conflict: bool
    ) -> Queue.Outcome:
        """The bounded repair loop -- dedupe against an in-flight repair, park
        after max rounds, and give the repair session instructions it can
        actually act on. Caught live: every failed integrate attempt spawned a
        fresh repair, and a merge-conflict repair without merge instructions
        worked on the item branch where nothing looked wrong -- an unbounded
        storm of paid sessions."""
        prefix = f"f_integrate_{work_item_id}_"
        raised: list[str] = []
        history: list[tuple[datetime, str]] = []
        resolved: set[str] = set()
        raised_by_this_job: set[str] = set()
        for event in await self._ledger_reader.all_for_project(job.project_id):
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
        retry_at = self._clock.now() + self._repair_backoff

        integration_branch = WorktreeNaming(job.project_id, job.cycle).integration_branch
        if merge_conflict:
            instructions = (
                f"This branch could not be merged into the shared integration branch "
                f"{integration_branch}. In this worktree run `git merge {integration_branch}`, "
                "resolve every conflict so both the integrated code's behavior and this "
                "item's changes survive, commit the merge, then re-run the verification "
                "commands."
            )
        else:
            instructions = (
                f"The result of merging this branch into {integration_branch} fails the checks "
                "below; that merge was undone. In this worktree run "
                f"`git merge {integration_branch}`, fix the cause without weakening the checks, "
                "commit, then re-run the failing command and the verification commands."
            )
        open_findings = [finding_id for finding_id in raised if finding_id not in resolved]
        if open_findings:
            # This job's own finding may have outlived a worker that died before it
            # enqueued the repair (#1890). The enqueue is idempotent by finding, so
            # asking again costs nothing when the repair is there.
            for finding_id in open_findings:
                if finding_id in raised_by_this_job:
                    await self._enqueue_repair(job, finding_id, detail, instructions)
            return Defer(
                retry_at=retry_at,
                detail=f"integration of {work_item_id!r} failing; repair in flight",
            )
        allowed = self._max_repair_rounds
        gate = (
            await self._human_gates.latest_for_job(job.id)
            if self._human_gates is not None
            else None
        )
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
                        work_item_id,
                        "integration",
                        RepairConvergence.IDENTICAL_FAILURES_BEFORE_PARKING,
                        detail,
                    ),
                )
            )
        if len(raised) >= allowed:
            return Park(
                HumanGateRequest(
                    kind="integrate_repair_exhausted",
                    prompt=(
                        f"work item {work_item_id!r} failed integration after "
                        f"{len(raised)} repair rounds; latest: {detail[:500]}. "
                        "Grant more repair rounds by answering "
                        f"--raw '{{\"max_rounds\": {len(raised) + 3}}}', or fix the "
                        "branch by hand and answer anything to retry."
                    ),
                )
            )

        await self._isolate_and_repair(job, detail, instructions)
        return Defer(
            retry_at=retry_at,
            detail=f"integration of {work_item_id!r} failed; repair enqueued",
        )

    async def _isolate_and_repair(self, job: JobRecord, detail: str, instructions: str) -> None:
        """The item is isolated (a finding + a repair job against it), but
        nothing about the rest of the phase is touched -- other items'
        build.integrate jobs proceed independently."""
        finding_id = f"f_integrate_{job.work_item_id}_{uuid4().hex[:8]}"
        now = self._clock.now()
        await self._ledger.record(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            engine_id=None,
            correlation_id=self._correlation.for_project(job.project_id).value,
            event=EngineEvent(
                kind=EventKind.FINDING_RAISED.value,
                at=now,
                payload={
                    "finding_id": finding_id,
                    "severity": Severity.HIGH.value,
                    "text": detail,
                },
            ),
        )
        await self._enqueue_repair(job, finding_id, detail, instructions)

    async def _enqueue_repair(
        self, job: JobRecord, finding_id: str, detail: str, instructions: str
    ) -> None:
        payload: dict[str, object] = {
            **dict(job.payload),
            "base_ref": WorktreeNaming(job.project_id, job.cycle).integration_branch,
            "repair_finding_id": finding_id,
            "repair_detail": f"{detail[:6000]}\n\n{instructions}",
        }
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "build.implement", f"repair-{finding_id}"
                ),
                work_item_id=job.work_item_id,
                payload=payload,
                requirement={"effort": Effort.LOW.name.lower()},
            )
        )
