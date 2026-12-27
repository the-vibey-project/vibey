# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replay cases for the design, deploy, review and visual handlers (SP2-A Task 8).

The same contract as ``test_build_handlers_replay.py``: the job sits READY in the fake queue,
the harness leases it, delivers it, lets the lease lapse and delivers the refreshed row
(attempt 2) to a NEW handler instance over the SAME persisted fakes, and the content of what
the handler left behind must not change.

What is compared, per case: the job rows (fan-out), the ledger entries, the gate rows (a
handler that parks must not raise a second gate on its redelivery), and whatever the
handler persists (specs, consents, inventories, review artifacts, the project's phase).

Two known allowances, both stated where they are made:

- The ledger is append-only and does not dedupe on identity (#1887), so a redelivery may
  restate an entry the first delivery wrote (``EntryBatches``; remove the allowance when the
  ledger dedupes on identity); anything new or different
  still fails.
- A stored value is overwritten by a redelivery (a spec file, a consent file), so the fakes
  keep the last write, exactly as the real stores do.

The project's phase transition is the repository's compare-and-set, through the shared fake
repository: a redelivery finds the project already where it was going and moves nothing
(#1888).
"""

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeHumanGateRepository, FakeJobRepository, make_job
from tests.application.replay.harness import (
    CallBatches,
    EntryBatches,
    ReplayCase,
    ReplayRig,
    assert_replay_is_idempotent,
    jobs_content,
)
from tests.application.test_deploy_design_and_acceptance import _valid_spec
from tests.application.test_deploy_execute_handler import _sample_spec as _execute_spec
from tests.application.test_deploy_review_routing import _sample_spec as _route_spec
from tests.application.test_design_synthesis_handler import spec as _synthesized_spec
from tests.application.test_review_demo_handler import (
    _notes_spec,
)
from tests.application.test_review_publish_handler import _Publisher, _spec, _Specs
from tests.application.test_visual_handler import inventory
from tests.fakes.deploy import FaultyCloudClient, InMemoryDeploymentStateStore
from tests.fakes.design import (
    InMemoryDesignSpecRepository,
    ScriptedResearchProvider,
    ScriptedSpecSynthesizer,
)
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.review import InMemoryReviewArtifactWriter, ScriptedAutomatedReviewRunner
from tests.fakes.visual import InMemoryVisualInventoryRepository, ScriptedInventoryProducer
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.park import Park
from vibey.application.engine.services.deploy_acceptance_handler import DeployAcceptanceHandler
from vibey.application.engine.services.deploy_cancel_handler import DeployCancelHandler
from vibey.application.engine.services.deploy_design_bridge_handler import DeployDesignBridgeHandler
from vibey.application.engine.services.deploy_execute_handler import DeployExecuteHandler
from vibey.application.engine.services.deploy_interview_handler import DeployInterviewHandler
from vibey.application.engine.services.deploy_plan_handler import DeployPlanHandler
from vibey.application.engine.services.deploy_review_demo_handler import DeployReviewDemoHandler
from vibey.application.engine.services.deploy_review_routing_handler import (
    DeployReviewRoutingHandler,
)
from vibey.application.engine.services.deploy_review_triage_handler import DeployReviewTriageHandler
from vibey.application.engine.services.deploy_rollback_handler import DeployRollbackHandler
from vibey.application.engine.services.deploy_synthesize_handler import DeploySynthesizeHandler
from vibey.application.engine.services.design_research_handler import DesignResearchHandler
from vibey.application.engine.services.design_spec_handler import DesignSpecHandler
from vibey.application.engine.services.design_synthesize_handler import DesignSynthesizeHandler
from vibey.application.engine.services.research_gap_records import ResearchGapRecords
from vibey.application.engine.services.review_collect_handler import ReviewCollectHandler
from vibey.application.engine.services.review_demo_handler import ReviewDemoHandler
from vibey.application.engine.services.review_deployment_choice_handler import (
    ReviewDeploymentChoiceHandler,
)
from vibey.application.engine.services.review_publish_handler import ReviewPublishHandler
from vibey.application.engine.services.review_triage_handler import ReviewTriageHandler
from vibey.application.engine.services.visual_inventory_handler import VisualInventoryHandler
from vibey.application.engine.services.visual_plan_handler import VisualPlanHandler
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.models.sovereign_research_unavailable import (
    SovereignResearchUnavailable,
)
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.research_gap import ResearchGap

NOW = datetime(2026, 11, 11, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


# --------------------------------------------------------------------------------- fakes


class PhaseEntries(EntryBatches):
    """A ``PhaseLedger`` that keeps the content of every append, split by delivery."""

    def __init__(self, phase: Phase, seeded: Sequence[LedgerEvent] = ()) -> None:
        super().__init__()
        self._phase = phase
        self._events: list[LedgerEvent] = list(seeded)

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return tuple(self._events)

    async def append_event(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        kind: EventKind,
        payload: dict[str, object],
    ) -> None:
        if not await self.restatements.admits(
            kind, payload, project_id=project_id, cycle=cycle, job_id=job_id
        ):
            return
        self.add(
            {
                "project_id": project_id,
                "cycle": cycle,
                "job_id": job_id,
                "kind": kind,
                "payload": dict(payload),
            },
            identified=self.restatements.identified(kind, payload),
        )
        event = self.event(self._phase, kind, payload, project_id, cycle, seq=len(self._events) + 1)
        # The stored row keeps the appending job, as the real ledger does.
        self._events.append(dataclasses.replace(event, job_id=job_id))

    @staticmethod
    def event(
        phase: Phase,
        kind: EventKind,
        payload: dict[str, object],
        project_id: UUID,
        cycle: int = 1,
        seq: int = 1,
    ) -> LedgerEvent:
        return LedgerEvent(
            event_id=uuid4(),
            project_id=project_id,
            cycle=cycle,
            phase=phase,
            seq=seq,
            kind=kind,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload=dict(payload),
            digest=Ledger.digest_event(payload),
        )


class DesignEntries(EntryBatches):
    """A ``DesignLedger`` that keeps the content of every append, split by delivery."""

    def __init__(self, seeded: Sequence[DesignEvent] = ()) -> None:
        super().__init__()
        self._events: list[DesignEvent] = list(seeded)

    async def all_for_project(self, project_id: UUID) -> tuple[DesignEvent, ...]:
        return tuple(self._events)

    async def append(
        self,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        engine_id: EngineId | None,
        event: DesignEvent,
    ) -> None:
        if not await self.restatements.admits(
            event.kind, event.payload, project_id=project_id, cycle=cycle, job_id=job_id
        ):
            return
        self.add(
            {
                "project_id": project_id,
                "cycle": cycle,
                "job_id": job_id,
                "engine_id": engine_id,
                "event": dataclasses.asdict(event),
            },
            identified=self.restatements.identified(event.kind, event.payload),
        )
        self._events.append(event)


class LastWrite:
    """A store that holds the last value written, as the real stores (a file each) do."""

    def __init__(self) -> None:
        self.value: object = None

    async def save_spec(self, project_id: UUID, spec: object) -> None:
        self.value = spec

    async def save_consent(self, project_id: UUID, consent: object) -> None:
        self.value = consent


class SpecBook:
    """Reads the accepted spec; keeps specs by cycle, last write wins (``save`` overwrites the
    cycle's file)."""

    def __init__(self, spec: object) -> None:
        self.spec = spec
        self.saved: dict[int, object] = {}

    async def load(self, project_id: UUID, cycle: int) -> object:
        return self.spec

    async def save(self, project_id: UUID, cycle: int, spec: object) -> None:
        self.saved[cycle] = spec


class CasProjects(InMemoryProjectRepository):
    """The one project row, behind the shared fake repository, whose compare-and-set the
    contract tests hold to PostgreSQL's."""

    def __init__(self, project_id: UUID, phase: Phase) -> None:
        self._project_id = project_id
        super().__init__(
            stored=[
                ProjectRecord(
                    project_id=project_id,
                    name="Demo Project",
                    repo_path=Path("/work/demo"),
                    phase=phase,
                    cycle=1,
                    max_cycles=3,
                    config={},
                    created_at=NOW,
                    updated_at=NOW,
                )
            ]
        )

    @property
    def project(self) -> ProjectRecord:
        return self._projects[self._project_id]

    @project.setter
    def project(self, record: ProjectRecord) -> None:
        self.write(record)

    def standing(self) -> dict[str, object]:
        return {"phase": self.project.phase, "cycle": self.project.cycle}


def _job(kind: str, phase: Phase, project_id: UUID | None = None, **fields: Any) -> JobRecord:
    return replace(make_job(project_id or uuid4()), kind=kind, phase=phase, **fields)


def _gates_content(gates: FakeHumanGateRepository) -> list[dict[str, object]]:
    return [dataclasses.asdict(record) for record in gates.raised]


async def _park_then_answer(
    handler: Any, gates: FakeHumanGateRepository, job: JobRecord, answer: dict[str, object]
) -> None:
    """A person answering the gate the handler raised: the setup of a case that replays the
    delivery AFTER the answer (not part of what is replayed)."""
    parked = await handler.handle(job)
    assert isinstance(parked, Park)
    raised = gates.raised[-1]
    await gates.answer(raised.gate_id, answer=answer, answered_by="adam")


# ---------------------------------------------------------------------- deploy_acceptance


def _deploy_acceptance(*, answered: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("deploy.spec", Phase.DEPLOY_DESIGN, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository()
        ledger = PhaseEntries(Phase.DEPLOY_DESIGN)
        consents = LastWrite()
        projects = CasProjects(project_id, Phase.DEPLOY_DESIGN)
        spec = _valid_spec()

        def handler() -> DeployAcceptanceHandler:
            return DeployAcceptanceHandler(
                ledger=ledger,
                gates=gates,
                jobs=jobs,
                projects=projects,
                clock=_Clock(),
                spec_provider=lambda _pid: spec,
                consent_store=consents,  # type: ignore[arg-type]
            )

        async def accept() -> None:
            await _park_then_answer(
                handler(),
                gates,
                job,
                {"verdict": "accept", "explicit_mutation_authorized": True},
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            prepare=accept if answered else None,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
                "consent": consents.value,
                "project": projects.standing(),
            },
        )

    return build


# ----------------------------------------------------------------------- deploy_design


def _deploy_interview(scratch: Path) -> ReplayRig:
    """The interview answered: the delivery under replay records it and enqueues synthesis."""
    project_id = uuid4()
    job = _job("deploy.interview", Phase.DEPLOY_DESIGN, project_id)
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    ledger = PhaseEntries(Phase.DEPLOY_DESIGN)

    def handler() -> DeployInterviewHandler:
        return DeployInterviewHandler(ledger=ledger, gates=gates, clock=_Clock(), jobs=jobs)

    async def answer() -> None:
        await _park_then_answer(handler(), gates, job, {"environment": "prod"})

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        prepare=answer,
        snapshot=lambda: {
            "ledger": ledger.after_delivery(),
            "jobs": jobs_content(jobs, job.id),
            "gates": _gates_content(gates),
        },
    )


def _deploy_synthesize(scratch: Path) -> ReplayRig:
    project_id = uuid4()
    job = _job("deploy.synthesize", Phase.DEPLOY_DESIGN, project_id)
    jobs = FakeJobRepository([job])
    answers = PhaseEntries.event(
        Phase.DEPLOY_DESIGN,
        EventKind.ANSWER_GIVEN,
        {"stage": "deploy_elicitation", "answer": {"environment": "prod", "region": "westeurope"}},
        project_id,
    )
    ledger = PhaseEntries(Phase.DEPLOY_DESIGN, seeded=[answers])
    specs = LastWrite()

    def handler() -> DeploySynthesizeHandler:
        return DeploySynthesizeHandler(
            ledger=ledger,
            clock=_Clock(),
            jobs=jobs,
            spec_store=specs,  # type: ignore[arg-type]
        )

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "ledger": ledger.after_delivery(),
            "jobs": jobs_content(jobs, job.id),
            "spec": specs.value,
        },
    )


# ---------------------------------------------------------------------- deploy_execute


def _deploy_execute(*, fails: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("deploy.execute", Phase.DEPLOY_EXECUTE, project_id)
        jobs = FakeJobRepository([job])
        ledger = PhaseEntries(Phase.DEPLOY_EXECUTE)
        projects = CasProjects(project_id, Phase.DEPLOY_EXECUTE)
        azure = FaultyCloudClient(fail_at=DeployStep.APPLY if fails else None)
        graph = CallBatches(
            lambda: azure.steps_run,
            expected_first=[DeployStep.DISCOVER, DeployStep.APPLY]
            if fails
            else [DeployStep.DISCOVER, DeployStep.APPLY, DeployStep.VERIFY],
        )
        spec = _execute_spec()
        consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

        def handler() -> DeployExecuteHandler:
            return DeployExecuteHandler(
                ledger=ledger,
                jobs=jobs,
                projects=projects,
                azure_client=azure,
                clock=_Clock(),
                spec_provider=lambda _pid: spec,
                consent_provider=lambda _pid: consent,
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "project": projects.standing(),
                # The graph steps, in order, delivery by delivery. The fake client appends
                # to `steps_run` on every call; the apply is keyed by the spec id
                # (`dep-<spec_id>`), so a redelivery applying the same spec lands on the same
                # deployment, and it is compared with the first delivery's calls, not forbidden.
                # A step more, fewer, out of order or doubled inside one delivery fails.
                "azure_steps": graph.after_delivery(),
            },
        )

    return build


# ----------------------------------------------------------------------- deploy_cancel


def _deploy_cancel(*, consented: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("deploy.cancel", Phase.DEPLOY_EXECUTE, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository(store=jobs.store)
        ledger = PhaseEntries(Phase.DEPLOY_EXECUTE)
        projects = CasProjects(project_id, Phase.DEPLOY_EXECUTE)
        cloud = FaultyCloudClient()
        spec = _execute_spec()
        consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)

        def handler() -> DeployCancelHandler:
            return DeployCancelHandler(
                ledgers={Phase.DEPLOY_EXECUTE: ledger},
                jobs=jobs,
                gates=gates,
                projects=projects,
                cloud_client=cloud,
                clock=_Clock(),
                spec_provider=lambda _pid: spec if consented else None,
                consent_provider=lambda _pid: consent,
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "project": projects.standing(),
                "gates": _gates_content(gates),
            },
        )

    return build


# --------------------------------------------------------------------- deploy_rollback


def _deploy_rollback(*, earlier: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        current = _execute_spec()
        codec = DeploymentSpecCodec()
        job = _job(
            "deploy.rollback",
            Phase.DEPLOY_REVIEW,
            project_id,
            payload={"from_spec_digest": codec.digest(current)},
        )
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository(store=jobs.store)
        specs = [dataclasses.replace(current, spec_id="spec-0")] if earlier else []
        ledger = PhaseEntries(
            Phase.DEPLOY_REVIEW,
            [
                _verification(project_id, seq, spec)
                for seq, spec in enumerate([*specs, current], start=1)
            ],
        )
        cloud = FaultyCloudClient()
        store = InMemoryDeploymentStateStore()
        consent = DeploymentConsent("c-1", current.scope_digest(), "user", NOW, True)

        def handler() -> DeployRollbackHandler:
            return DeployRollbackHandler(
                ledger=ledger,
                jobs=jobs,
                gates=gates,
                cloud_client=cloud,
                spec_store=store,
                consent_provider=lambda _pid: consent,
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
            },
        )

    return build


def _verification(project_id: UUID, seq: int, spec: DeploymentSpec) -> LedgerEvent:
    codec = DeploymentSpecCodec()
    return PhaseEntries.event(
        Phase.DEPLOY_EXECUTE,
        EventKind.ARTIFACT_PRODUCED,
        {
            "artifact_type": "deployment_verification",
            "spec": codec.to_payload(spec),
            "spec_digest": codec.digest(spec),
        },
        project_id,
        seq=seq,
    )


# ---------------------------------------------------------------- deploy_design_bridge


def _deploy_bridge(scratch: Path) -> ReplayRig:
    """The legacy DEPLOY phase bridged onto DEPLOY_DESIGN. It suppresses the compare-and-set
    miss itself (``contextlib.suppress(ValueError)``), so it runs against the faithful one."""
    project_id = uuid4()
    job = _job("deploy.design", Phase.DEPLOY, project_id)
    jobs = FakeJobRepository([job])
    projects = CasProjects(project_id, Phase.DEPLOY)

    def handler() -> DeployDesignBridgeHandler:
        return DeployDesignBridgeHandler(jobs=jobs, projects=projects)

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {"jobs": jobs_content(jobs, job.id), "project": projects.standing()},
    )


# --------------------------------------------------------------------------- deploy_plan


def _deploy_plan(scratch: Path) -> ReplayRig:
    """A plan mutates nothing, so a redelivery observes again and appends the same evaluation."""
    job = _job("deploy.plan", Phase.DEPLOY_DESIGN)
    jobs = FakeJobRepository([job])
    ledger = PhaseEntries(Phase.DEPLOY_DESIGN)
    cloud = FaultyCloudClient()
    steps = CallBatches(
        lambda: cloud.steps_run, expected_first=[DeployStep.DISCOVER, DeployStep.PLAN]
    )
    spec = _route_spec()

    def handler() -> DeployPlanHandler:
        return DeployPlanHandler(
            ledgers={Phase.DEPLOY_DESIGN: ledger},
            cloud_client=cloud,
            spec_provider=lambda _pid: spec,
        )

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "ledger": ledger.after_delivery(),
            "jobs": jobs_content(jobs, job.id),
            "cloud_steps": steps.after_delivery(),
        },
    )


# ---------------------------------------------------------------- deploy_review_routing


_ROUTE_TARGETS = {
    "approve": Phase.DONE,
    "loop_deploy_design": Phase.DEPLOY_DESIGN,
    "retry_deploy_execute": Phase.DEPLOY_EXECUTE,
    "abort": Phase.DONE,
    "loop_code_fix": Phase.DESIGN,
}


def _deploy_route(action: str) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        cleanup = action in {"abort", "loop_code_fix"}
        job = _job(
            "deploy.route",
            Phase.DEPLOY_REVIEW,
            project_id,
            payload={"action": action, "cleanup_ephemeral": cleanup},
        )
        jobs = FakeJobRepository([job])
        ledger = PhaseEntries(Phase.DEPLOY_REVIEW)
        projects = CasProjects(project_id, Phase.DEPLOY_REVIEW)
        azure = FaultyCloudClient()
        spec = _route_spec()
        consent = DeploymentConsent("c-1", spec.scope_digest(), "user", NOW, True)
        cleanups = CallBatches(
            lambda: azure.deleted_resources, expected_first=[spec.spec_id] if cleanup else []
        )

        def handler() -> DeployReviewRoutingHandler:
            return DeployReviewRoutingHandler(
                ledger=ledger,
                jobs=jobs,
                projects=projects,
                azure_client=azure,
                spec_provider=lambda _pid: spec,
                consent_provider=lambda _pid: consent,
            )

        def snapshot() -> dict[str, object]:
            assert projects.project.phase is _ROUTE_TARGETS[action]
            return {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "project": projects.standing(),
                # The ephemeral resources deleted, in order, delivery by delivery: the fake
                # client appends on every delete (a delete of a resource already gone is the
                # port's concern), so a redelivery's list is compared with the first's.
                "deleted": cleanups.after_delivery(),
            }

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=snapshot,
        )

    return build


# ----------------------------------------------------------------------- deploy_review


def _deploy_review(
    kind: str, answer: dict[str, object] | None, *, seeded: bool = False
) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job(kind, Phase.DEPLOY_REVIEW, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository()
        events = []
        if seeded and kind == "deploy.demo":
            events.append(
                PhaseEntries.event(
                    Phase.DEPLOY_EXECUTE,
                    EventKind.ARTIFACT_PRODUCED,
                    {
                        "artifact_type": "deployment_verification",
                        "outputs": {"endpoint": "https://live.example.test"},
                    },
                    project_id,
                )
            )
        if seeded and kind == "deploy.triage":
            events.append(
                PhaseEntries.event(
                    Phase.DEPLOY_EXECUTE,
                    EventKind.FINDING_RAISED,
                    {"failure_class": "policy_denial", "error": "denied by policy"},
                    project_id,
                )
            )
        ledger = PhaseEntries(Phase.DEPLOY_REVIEW, seeded=events)
        handler_type = (
            DeployReviewDemoHandler if kind == "deploy.demo" else DeployReviewTriageHandler
        )

        def handler() -> Any:
            return handler_type(ledger=ledger, human_gates=gates, jobs=jobs)

        async def answered() -> None:
            assert answer is not None
            await _park_then_answer(handler(), gates, job, answer)

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            prepare=answered if answer is not None else None,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
            },
        )

    return build


# --------------------------------------------------------------------- design_research


def _design_research(*, gap: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        job = _job("design.research", Phase.DESIGN, payload={"topic": "prior-art"})
        jobs = FakeJobRepository([job])
        ledger = DesignEntries()
        researcher: Any = ScriptedResearchProvider(
            fail_with=SovereignResearchUnavailable(
                "prior-art", "no web", evidence_name="prior-art.md"
            )
            if gap
            else None
        )

        def handler() -> DesignResearchHandler:
            return DesignResearchHandler(
                ledger=ledger,
                researcher=researcher,
                clock=_Clock(),
                engine_id=EngineId.CODEXLOOP,
                on_unavailable=ResearchOnUnavailable.RECORD_GAP
                if gap
                else ResearchOnUnavailable.GATE,
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
            },
        )

    return build


# ------------------------------------------------------------------- design_synthesis


def _design_synthesize(scratch: Path) -> ReplayRig:
    job = _job("design.synthesize", Phase.DESIGN)
    jobs = FakeJobRepository([job])
    gap = ResearchGapRecords.research_gap_records().event(
        ResearchGap("prior-art", "no web"), now=NOW, cycle=1
    )
    ledger = DesignEntries(seeded=[gap])
    specs = InMemoryDesignSpecRepository()

    def handler() -> DesignSynthesizeHandler:
        return DesignSynthesizeHandler(
            ledger=ledger, synthesizer=ScriptedSpecSynthesizer(_synthesized_spec()), specs=specs
        )

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "ledger": ledger.after_delivery(),
            "jobs": jobs_content(jobs, job.id),
            "spec": specs.specs.get((job.project_id, job.cycle)),
        },
    )


def _design_spec(scratch: Path) -> ReplayRig:
    job = _job("design.spec", Phase.DESIGN)
    jobs = FakeJobRepository([job])
    specs = InMemoryDesignSpecRepository()
    specs.specs[(job.project_id, job.cycle)] = _synthesized_spec()

    def handler() -> DesignSpecHandler:
        return DesignSpecHandler(specs=specs)

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "spec": specs.specs.get((job.project_id, job.cycle)),
            # Publishing overwrites, as the files do: what matters is what is published.
            "published": {(project, cycle): spec for project, cycle, spec in specs.published},
        },
    )


# ------------------------------------------------------------------------ review_collect


def _review_collect(answer: dict[str, object] | None) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("review.collect", Phase.REVIEW, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository()
        ledger = PhaseEntries(Phase.REVIEW)

        def handler() -> ReviewCollectHandler:
            return ReviewCollectHandler(ledger=ledger, gates=gates, jobs=jobs, clock=_Clock())

        async def answered() -> None:
            assert answer is not None
            await _park_then_answer(handler(), gates, job, answer)

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            prepare=answered if answer is not None else None,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
            },
        )

    return build


# --------------------------------------------------------------------------- review_demo


def _review_demo(*, reviewer: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        job = _job(
            "review.demo",
            Phase.REVIEW,
            payload={"run_commands": ["make run"], "summary": "what was built"},
        )
        jobs = FakeJobRepository([job])
        ledger = PhaseEntries(Phase.REVIEW)
        project = ProjectRecord(job.project_id, "p", scratch, Phase.REVIEW, 1, 3, {}, NOW, NOW)
        artifacts = InMemoryReviewArtifactWriter(InMemoryProjectRepository(stored=[project]))
        specs = InMemoryDesignSpecRepository()
        specs.specs[(job.project_id, job.cycle)] = _notes_spec()
        found = (
            AutomatedFinding(
                category="security", text="a secret in the diff", severity=Severity.HIGH
            ),
        )

        def handler() -> ReviewDemoHandler:
            return ReviewDemoHandler(
                specs=specs,
                ledger=ledger,
                artifacts=artifacts,
                jobs=jobs,
                clock=_Clock(),
                automated_reviewer=ScriptedAutomatedReviewRunner(default=found)
                if reviewer
                else None,
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                # The same paths are written again with the same content: an overwrite.
                "artifacts": artifacts.files,
                "executable": sorted(set(artifacts.executables)),
            },
        )

    return build


# ------------------------------------------------------------- review_deployment_choice


def _deployment_choice(
    answer: dict[str, object] | None,
    *,
    config: dict[str, object] | None = None,
) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("review.deployment_choice", Phase.REVIEW, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository()
        ledger = PhaseEntries(Phase.REVIEW)
        projects = CasProjects(project_id, Phase.REVIEW)
        projects.project = replace(projects.project, config=config or {})

        def handler() -> ReviewDeploymentChoiceHandler:
            return ReviewDeploymentChoiceHandler(
                ledger=ledger, gates=gates, jobs=jobs, projects=projects, clock=_Clock()
            )

        async def answered() -> None:
            assert answer is not None
            await _park_then_answer(handler(), gates, job, answer)

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            prepare=answered if answer is not None else None,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
                "project": projects.standing(),
            },
        )

    return build


# ----------------------------------------------------------------------- review_publish


def _review_publish(
    mode: str,
    answer: dict[str, object] | None,
) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("review.publish", Phase.REVIEW, project_id)
        jobs = FakeJobRepository([job])
        gates = FakeHumanGateRepository()
        ledger = PhaseEntries(Phase.REVIEW)
        projects = CasProjects(project_id, Phase.REVIEW)
        projects.project = replace(projects.project, config={"publish": {"mode": mode}})
        publisher = _Publisher()
        publishes = CallBatches(
            lambda: publisher.published, expected_first=None
        )  # pinned below: one publish per delivery that gets as far as publishing
        inspections = CallBatches(lambda: publisher.inspected, expected_first=None)

        def handler() -> ReviewPublishHandler:
            return ReviewPublishHandler(
                ledger=ledger,
                gates=gates,
                projects=projects,  # type: ignore[arg-type]
                specs=_Specs(_spec()),  # type: ignore[arg-type]
                publisher=publisher,
            )

        async def answered() -> None:
            assert answer is not None
            await _park_then_answer(handler(), gates, job, answer)
            inspections.skip_existing()

        def snapshot() -> dict[str, object]:
            published = publishes.after_delivery()
            inspected = inspections.after_delivery()
            # What one delivery does to the publisher: it inspects the checkout once, and
            # publishes once if it publishes at all (never twice inside a delivery).
            assert len(inspected["first"]) == 1  # type: ignore[arg-type]
            assert len(published["first"]) == (1 if (mode == "auto" or answer) else 0)  # type: ignore[arg-type]
            return {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "gates": _gates_content(gates),
                "project": projects.standing(),
                # The plans pushed, in order, delivery by delivery, not how many times: a retry "finishes the work instead
                # of repeating it" is the publisher's contract (PublisherInterface;
                # PublishResult.already_there). The fake publisher appends on every call; it
                # does not model that, so a redelivery's list is compared with the first
                # delivery's (the same plan again), not forbidden.
                "published": published,
                "inspected": inspected,
            }

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            prepare=answered if answer is not None else None,
            snapshot=snapshot,
        )

    return build


# ----------------------------------------------------------------------- review_triage


def _review_triage(*, findings: bool) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        project_id = uuid4()
        job = _job("review.triage", Phase.REVIEW, project_id)
        jobs = FakeJobRepository([job])
        seeded = (
            [
                PhaseEntries.event(
                    Phase.REVIEW,
                    EventKind.FINDING_RAISED,
                    {
                        "finding_id": "f-1",
                        "text": "Trim leading and trailing whitespace on note title during save.",
                    },
                    project_id,
                )
            ]
            if findings
            else []
        )
        ledger = PhaseEntries(Phase.REVIEW, seeded=seeded)
        projects = CasProjects(project_id, Phase.REVIEW)
        specs = SpecBook(_notes_spec())

        def handler() -> ReviewTriageHandler:
            return ReviewTriageHandler(
                ledger=ledger,
                specs=specs,
                jobs=jobs,
                clock=_Clock(),
                projects=projects,
                spec_store=specs,  # type: ignore[arg-type]
            )

        return ReplayRig(
            handler=handler(),
            job=job,
            jobs=jobs,
            redeliver=handler,
            snapshot=lambda: {
                "ledger": ledger.after_delivery(),
                "jobs": jobs_content(jobs, job.id),
                "project": projects.standing(),
                "carried_specs": dict(specs.saved),
            },
        )

    return build


# ----------------------------------------------------------------------------- visual


def _visual_inventory(scratch: Path) -> ReplayRig:
    job = _job("visual.inventory", Phase.VISUAL_DESIGN)
    jobs = FakeJobRepository([job])
    ledger = DesignEntries()
    inventories = InMemoryVisualInventoryRepository()

    def handler() -> VisualInventoryHandler:
        return VisualInventoryHandler(
            ledger=ledger,
            producer=ScriptedInventoryProducer(inventory()),
            inventories=inventories,
            jobs=jobs,
        )

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "ledger": ledger.after_delivery(),
            "jobs": jobs_content(jobs, job.id),
            "inventory": inventories.inventories.get((job.project_id, job.cycle)),
        },
    )


def _visual_plan(scratch: Path) -> ReplayRig:
    job = _job("visual.plan", Phase.VISUAL_DESIGN)
    jobs = FakeJobRepository([job])
    inventories = InMemoryVisualInventoryRepository()
    inventories.inventories[(job.project_id, job.cycle)] = inventory()

    def handler() -> VisualPlanHandler:
        return VisualPlanHandler(inventories=inventories)

    return ReplayRig(
        handler=handler(),
        job=job,
        jobs=jobs,
        redeliver=handler,
        snapshot=lambda: {
            "inventory": inventories.inventories.get((job.project_id, job.cycle)),
            "published": bool(inventories.published),
        },
    )


# The census (tests/meta/test_every_handler_has_a_replay_case.py) reads `kind="..."` of each
# ReplayCase( call inside the `CASES = (...)` of a test_*_replay.py by AST, so a kind is a
# string literal, not a variable, and a case only counts if it is in CASES and CASES is what
# the parametrized test below runs.
CASES = (
    ReplayCase(
        name="a deployment spec waiting for a person",
        kind="deploy_acceptance",
        build=_deploy_acceptance(answered=False),
    ),
    ReplayCase(
        name="an accepted deployment spec grants consent and starts the execution",
        kind="deploy_acceptance",
        build=_deploy_acceptance(answered=True),
    ),
    ReplayCase(
        name="an answered interview enqueues the synthesis",
        kind="deploy_interview",
        build=_deploy_interview,
    ),
    ReplayCase(
        name="the synthesis saves the spec and enqueues it",
        kind="deploy_synthesize",
        build=_deploy_synthesize,
    ),
    ReplayCase(
        name="a cancel with nothing deployed abandons the project",
        kind="deploy_cancel",
        build=_deploy_cancel(consented=True),
    ),
    ReplayCase(
        name="a cancel without a spec abandons the project",
        kind="deploy_cancel",
        build=_deploy_cancel(consented=False),
    ),
    ReplayCase(
        name="a rollback re-applies the earlier state once",
        kind="deploy_rollback",
        build=_deploy_rollback(earlier=True),
    ),
    ReplayCase(
        name="a rollback with no earlier state waits for a person",
        kind="deploy_rollback",
        build=_deploy_rollback(earlier=False),
    ),
    ReplayCase(
        name="a verified deployment hands over to review",
        kind="deploy_execute",
        build=_deploy_execute(fails=False),
    ),
    ReplayCase(
        name="a failed deployment hands over to triage",
        kind="deploy_execute",
        build=_deploy_execute(fails=True),
    ),
    ReplayCase(
        name="a demo waiting for a person",
        kind="deploy_review_demo",
        build=_deploy_review("deploy.demo", None),
    ),
    ReplayCase(
        name="an approved demo enqueues the routing",
        kind="deploy_review_demo",
        build=_deploy_review("deploy.demo", {"verdict": "approve"}, seeded=True),
    ),
    ReplayCase(
        name="an answered triage enqueues the routing",
        kind="deploy_review_triage",
        build=_deploy_review("deploy.triage", {"choice": "RETRY_DEPLOY_EXECUTE"}, seeded=True),
    ),
    ReplayCase(
        name="the legacy deploy phase is bridged to deploy design",
        kind="deploy_design_bridge",
        build=_deploy_bridge,
    ),
    ReplayCase(name="a deployment plan is evaluated", kind="deploy_plan", build=_deploy_plan),
    ReplayCase(
        name="a review routed as approve",
        kind="deploy_review_routing",
        build=_deploy_route("approve"),
    ),
    ReplayCase(
        name="a review routed as loop_deploy_design",
        kind="deploy_review_routing",
        build=_deploy_route("loop_deploy_design"),
    ),
    ReplayCase(
        name="a review routed as retry_deploy_execute",
        kind="deploy_review_routing",
        build=_deploy_route("retry_deploy_execute"),
    ),
    ReplayCase(
        name="a review routed as abort",
        kind="deploy_review_routing",
        build=_deploy_route("abort"),
    ),
    ReplayCase(
        name="a review routed as loop_code_fix",
        kind="deploy_review_routing",
        build=_deploy_route("loop_code_fix"),
    ),
    ReplayCase(
        name="a research result is recorded as untrusted",
        kind="design_research",
        build=_design_research(gap=False),
    ),
    ReplayCase(
        name="an unavailable research records a gap",
        kind="design_research",
        build=_design_research(gap=True),
    ),
    ReplayCase(
        name="a synthesized spec states the gaps",
        kind="design_synthesize",
        build=_design_synthesize,
    ),
    ReplayCase(name="a spec is published", kind="design_spec", build=_design_spec),
    ReplayCase(
        name="a review waiting for a verdict",
        kind="review_collect",
        build=_review_collect(None),
    ),
    ReplayCase(
        name="an accepted review enqueues the triage",
        kind="review_collect",
        build=_review_collect({"verdict": "accept"}),
    ),
    ReplayCase(
        name="requested changes become findings",
        kind="review_collect",
        build=_review_collect({"verdict": "changes", "feedback": ["fix the title", "add a test"]}),
    ),
    ReplayCase(name="the demo artifacts", kind="review_demo", build=_review_demo(reviewer=False)),
    ReplayCase(
        name="a deployment choice waiting for a person",
        kind="review_deployment_choice",
        build=_deployment_choice(None),
    ),
    ReplayCase(
        name="an automated review raises each finding once",
        kind="review_demo",
        build=_review_demo(reviewer=True),
    ),
    ReplayCase(
        name="declining deployment finishes the project locally",
        kind="review_deployment_choice",
        build=_deployment_choice({"choice": "local_only"}),
    ),
    ReplayCase(
        name="opting in hands over to deploy design",
        kind="review_deployment_choice",
        build=_deployment_choice({"choice": "deploy"}),
    ),
    ReplayCase(
        name="declining deployment on a project that publishes hands over to publishing",
        kind="review_deployment_choice",
        build=_deployment_choice({"choice": "local_only"}, config={"publish": {"mode": "auto"}}),
    ),
    ReplayCase(
        name="auto publishing finishes the project",
        kind="review_publish",
        build=_review_publish("auto", None),
    ),
    ReplayCase(
        name="a publish interview waiting for a person",
        kind="review_publish",
        build=_review_publish("interview", None),
    ),
    ReplayCase(
        name="an accepted publish interview publishes",
        kind="review_publish",
        build=_review_publish("interview", {"choice": "accept_defaults"}),
    ),
    ReplayCase(
        name="a review without findings routes to the deployment choice",
        kind="review_triage",
        build=_review_triage(findings=False),
    ),
    ReplayCase(
        name="clear findings loop back to build",
        kind="review_triage",
        build=_review_triage(findings=True),
    ),
    ReplayCase(
        name="the inventory and its plan job", kind="visual_inventory", build=_visual_inventory
    ),
    ReplayCase(name="the published plan", kind="visual_plan", build=_visual_plan),
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.kind}: {case.name}")
async def test_a_redelivered_job_leaves_what_one_delivery_left(
    case: ReplayCase, tmp_path: Path
) -> None:
    await assert_replay_is_idempotent(case, tmp_path)


def test_every_case_defined_here_is_run() -> None:
    defined = [value for value in globals().values() if isinstance(value, ReplayCase)]
    assert defined == []  # no stray module-level case outside CASES
    assert len(CASES) == len({(case.kind, case.name) for case in CASES})
