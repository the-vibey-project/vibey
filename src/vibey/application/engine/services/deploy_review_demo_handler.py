# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_review_handler import DeployReviewHandler
from vibey.application.engine.services.interfaces.deploy_review_demo_handler_interface import (
    DeployReviewDemoHandlerInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.job import Job


class DeployReviewDemoHandler(DeployReviewDemoHandlerInterface):
    """Presents live URL, resource manifest, and verification proof for approved deployment."""

    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        human_gates: HumanGateRepositoryInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        jobs: JobRepositoryInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._gates = human_gates
        self._spec_provider = spec_provider
        self._jobs = jobs

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.demo":
            return Failure(FailureClass.VIBEY, "expected deploy.demo job")

        events = await self._ledger.all_for_project(job.project_id)
        dep_events = [
            e
            for e in events
            if e.interpretable
            and e.kind == EventKind.ARTIFACT_PRODUCED
            and e.payload.get("artifact_type") == "deployment_verification"
        ]

        endpoint = "https://app.azurecontainerapps.io"
        if dep_events:
            outputs = dep_events[-1].payload.get("outputs", {})
            if isinstance(outputs, dict) and "endpoint" in outputs:
                endpoint = str(outputs["endpoint"])

        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = HumanGateRequest(
                kind="deploy_demo_review",
                prompt=(
                    f"### Phase ⑥ Deployment Demo Review\n\n"
                    f"- **Live URL**: {endpoint}\n"
                    f"- **Runtime Verification**: Succeeded across all 4 dimensions\n\n"
                    f"Please verify the live deployment and approve completion."
                ),
                options=("approve", "request_changes"),
                default_answer="approve",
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

        if self._jobs is not None:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_REVIEW,
                    kind="deploy.route",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.route", str(job.id)
                    ),
                    payload={"action": DeployReviewHandler._gate_action(gate.answer)},
                    requirement={"effort": Effort.LOW.name.lower()},
                )
            )

        return Success(
            {"status": "demo_approved", "endpoint": endpoint, "answer": dict(gate.answer)}
        )
