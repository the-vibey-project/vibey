# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Bridges the REVIEW-side deployment opt-in onto the deploy stage set.

``ReviewDeploymentChoiceHandler`` -- deliberately unchanged; the protected
system test pins its exact behavior -- transitions REVIEW to the legacy
single ``Phase.DEPLOY`` and enqueues kind ``deploy.design``, which no
stage-set handler accepts. This handler owns that kind: it completes the
legacy bridge (``DEPLOY -> DEPLOY_DESIGN``, a legal edge in the phase
machine) and enqueues the real ``deploy.interview`` job, replaying in
production exactly what the system test performs manually.
"""

import contextlib

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.deploy_design_bridge_handler_interface import (
    DeployDesignBridgeHandlerInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_transitioner_interface import (
    ProjectTransitionerInterface,
)
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job


class DeployDesignBridgeHandler(DeployDesignBridgeHandlerInterface):
    def __init__(
        self,
        *,
        jobs: JobRepositoryInterface,
        projects: ProjectTransitionerInterface | object,
    ) -> None:
        self._jobs = jobs
        self._projects = projects

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.design":
            return Failure(FailureClass.VIBEY, "expected deploy.design job")

        if hasattr(self._projects, "transition"):
            # A CAS miss (ValueError) means a replay or another worker
            # already moved the project past DEPLOY. The enqueue below is
            # idempotent, so "already bridged" settles as success, not a
            # poison nack.
            with contextlib.suppress(ValueError):
                await self._projects.transition(
                    job.project_id,
                    expected=Phase.DEPLOY,
                    to=Phase.DEPLOY_DESIGN,
                )

        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.DEPLOY_DESIGN,
                kind="deploy.interview",
                idempotency_key=Job.idempotency_key(
                    job.project_id, job.cycle, "deploy.interview", "entry"
                ),
                requirement={"effort": Effort.HIGH.name.lower()},
            )
        )
        return Success({"status": "bridged", "target_phase": Phase.DEPLOY_DESIGN.value})
