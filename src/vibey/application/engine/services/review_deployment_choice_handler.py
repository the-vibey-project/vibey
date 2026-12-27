# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Durable ``review.deployment_choice`` handler (M7 task 7.7 & 7.8).

Presents the explicit deployment opt-in / opt-out choice gate:
- Default is explicitly ``local_only`` (silence / no default is never treated as consent).
- If opted out: records ``DeploymentDeclined``, transitions project to ``Phase.DONE``
  with ``completion_mode = "local"``, and enqueues zero deployment jobs. A project whose
  ``[publish] mode`` is not ``off`` is not DONE yet: it hands off to ``review.publish``
  (``completion_mode = "local_then_publish"``), which gets the work onto GitHub first and
  then finishes the project.
- If opted in: records ``DeploymentOptedIn`` and hands off to Phase 4 (``deploy.design``).
"""

from __future__ import annotations

from collections.abc import Sequence

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.application.engine.services.interfaces.review_deployment_choice_handler_interface import (
    ReviewDeploymentChoiceHandlerInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.publish_config import PublishConfig


class ReviewDeploymentChoiceHandler(ReviewDeploymentChoiceHandlerInterface):
    @staticmethod
    def can_enqueue_deployment_design(events: Sequence[LedgerEvent]) -> bool:
        """Evaluates DEPLOY_DESIGN guard: only explicit DeploymentOptedIn allows
        enqueueing Phase 4 deployment jobs."""
        latest_decision: EventKind | None = None
        for e in sorted(events, key=lambda ev: ev.seq):
            if e.interpretable and e.kind in (
                EventKind.DEPLOYMENT_OPTED_IN,
                EventKind.DEPLOYMENT_DECLINED,
            ):
                latest_decision = e.kind
        return latest_decision is EventKind.DEPLOYMENT_OPTED_IN

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        gates: HumanGateRepositoryInterface,
        jobs: JobRepositoryInterface,
        projects: ProjectTransitionerInterface | object,
        clock: ClockInterface,
    ) -> None:
        self._ledger = ledger
        self._gates = gates
        self._jobs = jobs
        self._projects = projects
        self._clock = clock

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "review.deployment_choice":
            return Failure(FailureClass.VIBEY, "expected review.deployment_choice job")

        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = HumanGateRequest(
                kind="choice",
                prompt=HubScopeSupport.DEPLOYMENT_OPT_IN_PROMPT,
                options=HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS,
                default_answer=HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS[0],
            )
            raised_gate = await self._gates.raise_gate(job.project_id, job.id, request)
            return Park(request, gate=raised_gate)

        if gate.answer is None:
            return Park(
                HumanGateRequest(
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                    default_answer=gate.default_answer,
                )
            )

        answer_data = gate.answer
        choice = str(
            answer_data.get("choice")
            or answer_data.get("decision")
            or gate.default_answer
            or "local_only"
        ).lower()

        if choice == "deploy":
            await self._ledger.append_event(
                project_id=job.project_id,
                cycle=job.cycle,
                job_id=job.id,
                kind=EventKind.DEPLOYMENT_OPTED_IN,
                payload={"choice": "deploy"},
            )
            events = await self._ledger.all_for_project(job.project_id)
            if not ReviewDeploymentChoiceHandler.can_enqueue_deployment_design(events):
                return Failure(
                    FailureClass.VIBEY,
                    "cannot enqueue deployment design without explicit opt-in",
                )

            if hasattr(self._projects, "transition"):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.REVIEW,
                    to=Phase.DEPLOY,
                )

            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY,
                    kind="deploy.design",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.design", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )
            return Success({"decision": "opted_in", "completion_mode": "deploy"})

        # Opt-out: record decline and complete locally
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DEPLOYMENT_DECLINED,
            payload={"choice": "local_only"},
        )

        try:
            publishing = await self._publishing(job)
        except ConfigError as exc:
            return Failure(FailureClass.VIBEY, f"the [publish] settings are not valid: {exc}")
        if publishing:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.REVIEW,
                    kind="review.publish",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "review.publish", str(job.id)
                    ),
                    requirement={"effort": Effort.LOW.name.lower()},
                )
            )
            return Success({"decision": "declined", "completion_mode": "local_then_publish"})

        if hasattr(self._projects, "transition"):
            await self._projects.transition(
                job.project_id,
                expected=Phase.REVIEW,
                to=Phase.DONE,
            )

        return Success({"decision": "declined", "completion_mode": "local"})

    async def _publishing(self, job: JobRecord) -> bool:
        """Whether this project publishes its work before it is DONE (`[publish] mode`)."""
        if not hasattr(self._projects, "get"):
            return False
        project = await self._projects.get(job.project_id)
        return project is not None and PublishConfig.from_data(project.config).mode != "off"
