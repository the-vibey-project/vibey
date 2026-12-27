# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.deploy_interview_handler_interface import (
    DeployInterviewHandlerInterface,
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
from vibey.domain.engine.services.job import Job


class DeployInterviewHandler(DeployInterviewHandlerInterface):
    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        gates: HumanGateRepositoryInterface,
        clock: ClockInterface,
        jobs: JobRepositoryInterface | None = None,
    ) -> None:
        self._ledger = ledger
        self._gates = gates
        self._clock = clock
        self._jobs = jobs

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.interview":
            return Failure(FailureClass.VIBEY, "expected deploy.interview job")

        gate = await self._gates.latest_for_job(job.id)
        if gate is None:
            request = HumanGateRequest(
                kind="deploy_interview",
                prompt=(
                    "Deployment Elicitation: Please provide Azure target, "
                    "topology, and recovery parameters."
                ),
                options=("accept_defaults", "custom"),
                default_answer="accept_defaults",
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

        # Record answer to ledger
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.QUESTION_ASKED,
            payload={"stage": "deploy_elicitation", "prompt": gate.prompt},
        )
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.ANSWER_GIVEN,
            payload={"stage": "deploy_elicitation", "answer": gate.answer},
        )

        if self._jobs is not None:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_DESIGN,
                    kind="deploy.synthesize",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.synthesize", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )

        return Success({"status": "interview_completed", "answer": gate.answer})
