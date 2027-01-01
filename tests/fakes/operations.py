# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The operator's stores in memory: notices, failures, priorities, budgets, abandonment,
ULTRA and failover records. Each plans with the same domain policy as its PostgreSQL adapter."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from tests.fakes.project_events import ProjectEvents
from tests.fakes.queue import FakeJobRepository, InMemoryQueueStore
from vibey.application.engine.contracts.abandonment_report import AbandonmentReport
from vibey.application.engine.contracts.cap_change_outcome import CapChangeOutcome
from vibey.application.engine.contracts.config_refresh_report import ConfigRefreshReport
from vibey.application.engine.contracts.design_skip_report import DesignSkipReport
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.services.build_kickoff import BuildKickoff
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.domain.engine.contracts.cap_request import CapRequest
from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.abandonment_verdict import AbandonmentVerdict
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.deployment_decision import DeploymentDecision
from vibey.domain.engine.models.deployment_start_refused import DeploymentStartRefused
from vibey.domain.engine.models.design_skip_refused import DesignSkipRefused
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.priority_refusal import PriorityRefusal
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.models.unknown_job import UnknownJob
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.abandonment import Abandonment
from vibey.domain.engine.services.budget_caps import BudgetCaps
from vibey.domain.engine.services.claim_order import ClaimOrder
from vibey.domain.engine.services.config_refresh import ConfigRefresh
from vibey.domain.engine.services.cycle_caps import CycleCaps
from vibey.domain.engine.services.deploy_skip import DeploySkip
from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import PhaseSupport
from vibey.domain.engine.services.queue_priority import QueuePriority
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.postgres_failover_store import PostgresFailoverStore
from vibey.infrastructure.engine.repositories.budget_cap_draft_builder import BudgetCapDraftBuilder
from vibey.infrastructure.engine.repositories.gate_notice_draft_builder import (
    GateNoticeDraftBuilder,
)
from vibey.infrastructure.engine.repositories.gate_withdrawn_draft_builder import (
    GateWithdrawnDraftBuilder,
)
from vibey.infrastructure.engine.repositories.job_failed_draft_builder import JobFailedDraftBuilder
from vibey.infrastructure.engine.repositories.postgres_ultra_control_store import (
    PostgresUltraControlStore,
)
from vibey.infrastructure.engine.repositories.priority_event_draft_builder import (
    PriorityEventDraftBuilder,
)


class InMemoryGateNoticeStore:
    """Implements `GateNoticeStoreInterface`."""

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events
        self._sent: dict[UUID, dict[UUID, set[int]]] = {}

    async def record(self, notice: GateNotice) -> bool:
        numbers = self._sent.setdefault(notice.project_id, {}).setdefault(notice.gate_id, set())
        if notice.notice in numbers:
            return False
        project = await self._events.require(notice.project_id)
        assert isinstance(project.phase, Phase)
        await self._events.ledger.append(
            GateNoticeDraftBuilder().draft(
                notice, cycle=project.cycle, phase=project.phase, at=self._events.clock.now()
            )
        )
        numbers.add(notice.notice)
        return True

    async def recorded(self, project_id: UUID) -> Mapping[UUID, frozenset[int]]:
        return {
            gate: frozenset(numbers) for gate, numbers in self._sent.get(project_id, {}).items()
        }


class InMemoryJobFailureHistory:
    """Implements `JobFailureHistoryInterface`."""

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events
        self._failures: dict[UUID, list[FailureSignature]] = {}

    async def record(self, job: JobRecord, signature: FailureSignature, *, detail: str) -> None:
        if not isinstance(job.phase, Phase):
            raise ValueError(f"job {job.id} is in phase {job.phase.value!r}, unknown here")
        await self._events.ledger.append(
            JobFailedDraftBuilder().draft(
                job, signature, detail=detail, phase=job.phase, at=self._events.clock.now()
            )
        )
        self._failures.setdefault(job.id, []).insert(0, signature)

    async def recent(self, job: JobRecord, *, limit: int) -> tuple[FailureSignature, ...]:
        return tuple(self._failures.get(job.id, [])[:limit])


class InMemoryUltraControlStore:
    """Implements `UltraControlStoreInterface`."""

    KINDS = PostgresUltraControlStore.KINDS
    WHAT = PostgresUltraControlStore.WHAT

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events

    async def record(
        self, project_id: UUID, kind: EventKind, payload: Mapping[str, object], *, at: datetime
    ) -> None:
        if kind not in self.KINDS:
            raise ValueError(f"{kind.value} is not {self.WHAT}")
        await self._events.append(await self._events.require(project_id), kind, payload, at)


class InMemoryFailoverStore(InMemoryUltraControlStore):
    """Implements `FailoverEventStoreInterface`: the same append, of failover kinds."""

    KINDS = PostgresFailoverStore.KINDS
    WHAT = PostgresFailoverStore.WHAT


class InMemoryProjectBudgetStore:
    """Implements `ProjectBudgetStoreInterface`."""

    def __init__(self, events: ProjectEvents) -> None:
        self._events = events

    async def apply(
        self, project_id: UUID, request: CapRequest, *, by: str, account: str, at: datetime
    ) -> CapChangeOutcome:
        project = await self._events.require(project_id)
        dollars, turns = LedgerBudgetSource.caps_from_config(project.config)
        changes = BudgetCaps.cap_change_planner().plan(CycleCaps(dollars, turns), request)
        if not changes:
            return CapChangeOutcome(project=project)
        config = dict(project.config)
        for change in changes:
            if change.new is None:
                config.pop(change.field.value, None)
            else:
                config[change.field.value] = change.new
        settled = self._events.projects.write(
            replace(project, config=config, updated_at=self._events.clock.now())
        )
        for change in changes:
            await self._events.ledger.append(
                BudgetCapDraftBuilder().build(settled, change, by=by, account=account, at=at)
            )
        return CapChangeOutcome(project=settled, changes=changes)


class InMemoryProjectConfigStore:
    """Implements `ProjectConfigStoreInterface`."""

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue
        self._rules = ConfigRefresh()

    async def preview(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
    ) -> ConfigRefreshReport:
        project = await self._events.require(project_id)
        jobs = tuple(
            job
            for job in self._queue.jobs.values()
            if job.project_id == project_id
            and job.state not in (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)
        )
        changes = self._rules.changes(project.config, declared, tables)
        planned = tuple(
            pair
            for job in jobs
            for pair in self._rules.commands(str(job.work_item_id), job.payload)
        )
        return ConfigRefreshReport(
            project=project,
            changes=changes,
            blockers=self._rules.blockers(
                phase=project.phase,
                cycle=project.cycle,
                max_cycles=project.max_cycles,
                stored=project.config,
                changes=changes,
                planned=planned,
                leased=sum(job.state is JobState.LEASED for job in jobs),
                replan=replan,
            ),
            unfinished_jobs=len(jobs),
            open_gates=0,
            replan=replan,
        )

    async def refresh(
        self,
        project_id: UUID,
        *,
        declared: Mapping[str, object],
        tables: Sequence[str],
        replan: bool,
        reason: str,
        by: str,
        account: str,
    ) -> ConfigRefreshReport:
        judged = await self.preview(project_id, declared=declared, tables=tables, replan=replan)
        if judged.blockers:
            raise ConfigRefreshRefused("; ".join(judged.blockers))
        config = self._rules.merged(judged.project.config, judged.changes)
        settled = self._events.projects.write(replace(judged.project, config=config))
        return replace(judged, project=settled, written=True)

    async def plan_again(
        self, project_id: UUID, *, cycle: int, keep_job_id: UUID, notes: str, by: str
    ) -> tuple[str, ...]:
        project = await self._events.require(project_id)
        if project.cycle != cycle:
            return ()
        mine = tuple(
            job
            for job in self._queue.jobs.values()
            if job.project_id == project_id and job.cycle == cycle and job.id != keep_job_id
        )
        jobs = tuple(
            job
            for job in mine
            if job.state not in (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)
        )
        blockers = self._rules.blockers(
            phase=project.phase,
            cycle=project.cycle,
            max_cycles=project.max_cycles,
            stored=project.config,
            changes=(),
            planned=(),
            leased=sum(job.state is JobState.LEASED for job in jobs),
            replan=True,
        )
        if any(DirectBuild.PAYLOAD_KEY in job.payload for job in mine):
            blockers += ("this plan is your own, so planning it again would only repeat it",)
        if blockers:
            return blockers
        for job in jobs:
            self._queue.jobs[job.id] = replace(job, state=JobState.CANCELLED)
        self._events.projects.write(replace(project, cycle=cycle + 1))
        await FakeJobRepository(store=self._queue).enqueue(
            EnqueueRequest(
                project_id=project_id,
                cycle=cycle + 1,
                phase=Phase.BUILD,
                kind="build.decompose",
                idempotency_key=Job.idempotency_key(
                    project_id, cycle + 1, "build.decompose", "entry"
                ),
            )
        )
        return ()


class InMemoryProjectAbandonmentStore:
    """Implements `ProjectAbandonmentStoreInterface`."""

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue

    async def preview(self, project_id: UUID) -> AbandonmentReport:
        project = await self._events.require(project_id)
        if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
            return AbandonmentReport(
                project=project, left=project.phase, already_abandoned=True, written=False
            )
        return AbandonmentReport(
            project=project,
            left=project.phase,
            already_abandoned=False,
            written=False,
            jobs=self._unsettled(project_id),
            gates=self._open_gates(project_id),
        )

    async def abandon(
        self, project_id: UUID, *, reason: str, by: str, account: str
    ) -> AbandonmentReport:
        policy = Abandonment.abandonment_policy()
        project = await self._events.require(project_id)
        if self._decide(project) is AbandonmentVerdict.ALREADY_ABANDONED:
            return AbandonmentReport(
                project=project,
                left=project.phase,
                already_abandoned=True,
                written=False,
                reason=reason,
                by=by,
                account=account,
            )
        left = Phase(project.phase.value)
        now = self._events.clock.now()
        gates = tuple(
            replace(
                gate,
                answer=dict(policy.withdrawn_answer()),
                answered_at=now,
                answered_by=by,
                answer_request_id=policy.request_id(project_id),
            )
            for gate in self._open_gates(project_id)
        )
        self._queue.gates.update({gate.gate_id: gate for gate in gates})
        jobs = self._unsettled(project_id)
        for job in jobs:
            self._queue.jobs[job.id] = replace(
                job,
                state=JobState.CANCELLED,
                lease_owner=None,
                lease_expires_at=None,
                updated_at=now,
            )
        settled = await self._events.projects.transition(
            project_id, expected=left, to=Phase.ABANDONED, guard=policy.guard
        )
        for gate in gates:
            await self._events.ledger.append(
                GateWithdrawnDraftBuilder().build(settled, gate, by=by, account=account)
            )
        return AbandonmentReport(
            project=settled,
            left=left,
            already_abandoned=False,
            written=True,
            jobs=jobs,
            gates=gates,
            reason=reason,
            by=by,
            account=account,
        )

    def _decide(self, project: ProjectRecord) -> AbandonmentVerdict:
        return Abandonment.abandonment_policy().decide(
            PhaseState(project.phase, project.cycle, project.max_cycles, project.updated_at)
        )

    def _unsettled(self, project_id: UUID) -> tuple[JobRecord, ...]:
        states = Abandonment.abandonment_policy().unsettled_states
        found = [
            job
            for job in self._queue.jobs.values()
            if job.project_id == project_id and job.state.value in states
        ]
        return tuple(sorted(found, key=lambda job: (job.created_at, job.id)))

    def _open_gates(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        found = [
            gate
            for gate in self._queue.gates.values()
            if gate.project_id == project_id and gate.answered_at is None
        ]
        return tuple(sorted(found, key=lambda gate: (gate.raised_at, gate.gate_id)))


class InMemoryJobPriorityStore:
    """Implements `JobPriorityStoreInterface`."""

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue
        self._next_bump = 0

    async def bump(
        self,
        job_id: UUID,
        *,
        context: PriorityContext,
        at: datetime,
        action: PriorityAction = PriorityAction.BUMP,
    ) -> PriorityChange:
        snapshot = self._snapshot(job_id, context.project_id)
        plan = QueuePriority.bump_planner().plan(job_id, snapshot, finished_ok=True)
        moved = []
        for moving in plan.moved:
            self._next_bump += 1
            self._set(moving, bump_seq=self._next_bump, bump_named=moving == job_id)
            moved.append(MovedJob(job_id=moving, bump_seq=self._next_bump, previous=None))
        if plan.named:
            self._set(job_id, bump_named=True)
        swept = self._clear(plan.swept, snapshot)
        note = ""
        if not moved and not plan.named:
            state = snapshot[job_id].state
            note = (
                f"it is {state.value}; nothing to move"
                if state in QueuePriority.FINISHED_STATES
                else "it is already bumped; nothing moved"
            )
        change = PriorityChange(
            action=action,
            requested_by=context.requested_by,
            target=job_id,
            moved=tuple(moved),
            kept=plan.kept,
            named=plan.named,
            note=note,
            swept=swept,
            skipped=plan.skipped,
        )
        await self._events.ledger.append(
            PriorityEventDraftBuilder().changed(change, context=context, at=at)
        )
        return change

    async def unbump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime
    ) -> PriorityChange:
        snapshot = self._snapshot(job_id, context.project_id)
        plan = QueuePriority.unbump_planner().plan(job_id, snapshot)
        moved = self._clear(plan.moved, snapshot)
        change = PriorityChange(
            action=PriorityAction.UNBUMP,
            requested_by=context.requested_by,
            target=job_id,
            moved=moved,
            note="" if plan.moved else "it is not bumped; nothing moved",
            swept=self._clear(plan.swept, snapshot),
            skipped=plan.skipped,
        )
        await self._events.ledger.append(
            PriorityEventDraftBuilder().changed(change, context=context, at=at)
        )
        return change

    async def refuse(self, refusal: PriorityRefusal, *, at: datetime) -> None:
        await self._events.ledger.append(PriorityEventDraftBuilder().refused(refusal, at=at))

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]:
        found = [
            job
            for job in self._queue.jobs.values()
            if job.project_id == project_id and job.state not in QueuePriority.FINISHED_STATES
        ]
        found.sort(
            key=lambda job: (
                job.state is not JobState.LEASED,
                job.bump_seq is None,
                job.bump_seq or 0,
                -job.priority,
                ClaimOrder().rank(job.kind),
                job.run_after,
                job.id,
            )
        )
        return tuple(
            QueueEntry(
                job=job,
                waiting_on=tuple(
                    sorted(
                        other
                        for other in self._queue.dependencies.get(job.id, ())
                        if self._queue.jobs[other].state is not JobState.SUCCEEDED
                    )
                ),
            )
            for job in found
        )

    def _snapshot(self, job_id: UUID, project_id: UUID) -> Mapping[UUID, QueuedJob]:
        jobs = {j.id: j for j in self._queue.jobs.values() if j.project_id == project_id}
        if job_id not in jobs:
            raise UnknownJob(job_id)
        return {
            job.id: QueuedJob(
                kind=job.kind,
                id=job.id,
                state=job.state,
                priority=job.priority,
                run_after=job.run_after,
                bump_seq=job.bump_seq,
                depends_on=tuple(sorted(self._queue.dependencies.get(job.id, ()))),
                bump_named=job.bump_named,
                phase_known=isinstance(job.phase, Phase),
            )
            for job in jobs.values()
        }

    def _set(self, job_id: UUID, **changes: Any) -> None:
        self._queue.jobs[job_id] = replace(
            self._queue.jobs[job_id], updated_at=self._queue.clock.now(), **changes
        )

    def _clear(
        self, ids: tuple[UUID, ...], snapshot: Mapping[UUID, QueuedJob]
    ) -> tuple[MovedJob, ...]:
        for job_id in ids:
            self._set(job_id, bump_seq=None, bump_named=False)
        return tuple(
            MovedJob(job_id=job_id, bump_seq=None, previous=snapshot[job_id].bump_seq)
            for job_id in ids
        )


class InMemoryDesignSkipStore:
    """Implements `DesignSkipStoreInterface`."""

    DONE = (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue

    async def preview(self, project_id: UUID) -> DesignSkipReport:
        jobs = self._design_jobs(project_id)
        return DesignSkipReport(
            unfinished_jobs=len(jobs),
            open_gates=0,
            running_jobs=sum(job.state is JobState.LEASED for job in jobs),
        )

    async def skip(
        self, project_id: UUID, *, direct: DirectBuild, criteria: int, by: str
    ) -> ProjectRecord:
        project = await self._events.require(project_id)
        jobs = self._design_jobs(project_id)
        if project.phase is not Phase.DESIGN or any(j.state is JobState.LEASED for j in jobs):
            raise DesignSkipRefused("not skippable")
        guard = PhaseSupport.evaluate_transition(
            PhaseState(Phase.DESIGN, project.cycle, project.max_cycles, datetime.now(UTC)),
            TransitionRequest(
                Phase.BUILD,
                "design skipped",
                TransitionEvidence(
                    acceptance_criteria=criteria,
                    open_blocking_questions=0,
                    unsettled_design_jobs=0,
                    user_verdict=UserVerdict.ACCEPT,
                    visual_decision=VisualDecision.DECLINED,
                ),
            ),
        )
        if guard != PhaseSupport.ALLOWED:
            raise DesignSkipRefused("; ".join(guard.violations))
        for job in jobs:
            self._queue.jobs[job.id] = replace(job, state=JobState.CANCELLED)
        settled = await self._events.projects.transition(
            project_id, expected=Phase.DESIGN, to=Phase.BUILD
        )
        jobs = FakeJobRepository(store=self._queue)
        await jobs.enqueue(BuildKickoff.build_decompose_request(settled, direct))
        return settled

    def _design_jobs(self, project_id: UUID) -> tuple[JobRecord, ...]:
        return tuple(
            job
            for job in self._queue.jobs.values()
            if job.project_id == project_id
            and job.phase is Phase.DESIGN
            and job.state not in InMemoryDesignSkipStore.DONE
        )


class InMemoryDeploymentStartStore:
    """Implements `DeploymentStartStoreInterface`."""

    FROM = (Phase.INTAKE, Phase.DONE)

    def __init__(self, events: ProjectEvents, queue: InMemoryQueueStore) -> None:
        self._events = events
        self._queue = queue

    async def start(self, project_id: UUID, *, by: str) -> ProjectRecord:
        project = await self._events.projects.get(project_id)
        if project is None or project.phase not in InMemoryDeploymentStartStore.FROM:
            raise DeploymentStartRefused(
                f"project {project_id} is "
                f"{'unknown' if project is None else 'in ' + project.phase.value}: deployment "
                "can be started only for a new project or a finished one"
            )
        assert isinstance(project.phase, Phase)
        outcome = PhaseSupport.evaluate_transition(
            PhaseState(project.phase, project.cycle, project.max_cycles, datetime.now(UTC)),
            TransitionRequest(
                Phase.DEPLOY,
                "deploy start",
                TransitionEvidence(deployment_decision=DeploymentDecision.OPTED_IN),
            ),
        )
        if outcome != PhaseSupport.ALLOWED:
            raise DeploymentStartRefused("; ".join(outcome.violations))
        for other in await self._events.projects.list_all():
            if (
                other.project_id != project_id
                and other.repo_path == project.repo_path
                and other.phase not in (Phase.ABANDONED, Phase.DONE)
            ):
                raise CheckoutHeld(
                    str(project.repo_path),
                    holder_id=other.project_id,
                    holder_phase=other.phase.value,
                    reopening=True,
                )
        self._events.projects.write(replace(project, config=DeploySkip.without(project.config)))
        payload: dict[str, object] = {"choice": "deploy", "source": "deploy.start", "by": by}
        await self._events.ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=project.cycle,
                phase=project.phase,
                kind=EventKind.DEPLOYMENT_OPTED_IN,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=uuid4(),
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
        settled = await self._events.projects.transition(
            project_id, expected=project.phase, to=Phase.DEPLOY
        )
        await FakeJobRepository(store=self._queue).enqueue(
            EnqueueRequest(
                project_id=project_id,
                cycle=project.cycle,
                phase=Phase.DEPLOY,
                kind="deploy.design",
                idempotency_key=Job.idempotency_key(
                    project_id, project.cycle, "deploy.design", f"start-{uuid4()}"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )
        return settled
