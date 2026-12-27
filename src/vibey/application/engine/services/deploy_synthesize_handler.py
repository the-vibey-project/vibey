# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deploy_design_handler import DeployDesignHandler
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.deploy_synthesize_handler_interface import (
    DeploySynthesizeHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_spec_store_interface import (
    DeploymentSpecStoreInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job


class DeploySynthesizeHandler(DeploySynthesizeHandlerInterface):
    def __init__(
        self,
        *,
        ledger: PhaseLedgerInterface,
        clock: ClockInterface,
        jobs: JobRepositoryInterface | None = None,
        spec_store: DeploymentSpecStoreInterface | None = None,
        deploy: DeployConfig | None = None,
    ) -> None:
        self._ledger = ledger
        self._clock = clock
        self._jobs = jobs
        self._spec_store = spec_store
        self._deploy = deploy if deploy is not None else DeployConfig()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.synthesize":
            return Failure(FailureClass.VIBEY, "expected deploy.synthesize job")

        if self._spec_store is not None:
            events = await self._ledger.all_for_project(job.project_id)
            answers: Mapping[str, object] = {}
            for event in events:
                if (
                    event.interpretable
                    and event.kind == EventKind.ANSWER_GIVEN
                    and event.payload.get("stage") == "deploy_elicitation"
                ):
                    answer = event.payload.get("answer")
                    if isinstance(answer, Mapping):
                        answers = answer
            spec = DeployDesignHandler.build_deployment_spec(
                project_id=job.project_id, cycle=job.cycle, answers=answers, deploy=self._deploy
            )
            errors = spec.validate()
            if errors:
                return Failure(
                    FailureClass.WORK, f"synthesized deployment spec invalid: {'; '.join(errors)}"
                )
            await self._spec_store.save_spec(job.project_id, spec)

        # Synthesize deployment artifacts
        await self._ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.ARTIFACT_PRODUCED,
            payload={
                "artifact_type": "deployment_spec",
                "path": ".vibey/context/deploy/deployment-spec.md",
                "provenance": "trusted",
            },
        )

        if self._jobs is not None:
            await self._jobs.enqueue(
                EnqueueRequest(
                    project_id=job.project_id,
                    cycle=job.cycle,
                    phase=Phase.DEPLOY_DESIGN,
                    kind="deploy.spec",
                    idempotency_key=Job.idempotency_key(
                        job.project_id, job.cycle, "deploy.spec", str(job.id)
                    ),
                    requirement={"effort": Effort.HIGH.name.lower()},
                )
            )

        return Success({"status": "synthesized", "artifacts": ["deployment-spec.md"]})
