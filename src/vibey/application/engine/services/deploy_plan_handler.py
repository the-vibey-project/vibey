# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `deploy.plan` job: evaluate the plan where the cloud client lives, record it (#507)."""

from collections.abc import Callable, Mapping
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.deployment_plan_evaluator import DeploymentPlanEvaluator
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.deploy_plan_handler_interface import (
    DeployPlanHandlerInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_evaluator_interface import (
    DeploymentPlanEvaluatorInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import PhaseLedgerInterface
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.deployment_spec import DeploymentSpec


class DeployPlanHandler(DeployPlanHandlerInterface):
    """Mutates nothing, so it never parks: ambiguity parks where a mutation waits on it. A replay
    appends a second evaluation, which is a new observation and not a correction."""

    def __init__(
        self,
        *,
        ledgers: Mapping[Phase, PhaseLedgerInterface],
        cloud_client: CloudClientPortInterface,
        spec_provider: Callable[[UUID], DeploymentSpec | None] | None = None,
        evaluator: DeploymentPlanEvaluatorInterface | None = None,
    ) -> None:
        self._ledgers = ledgers
        self._client = cloud_client
        self._spec_provider = spec_provider
        self._evaluator = evaluator or DeploymentPlanEvaluator()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "deploy.plan":
            return Failure(FailureClass.VIBEY, "expected deploy.plan job")
        ledger = self._ledgers.get(job.phase) if isinstance(job.phase, Phase) else None
        if ledger is None:
            return Failure(FailureClass.VIBEY, f"deploy.plan has no ledger for phase {job.phase}")

        payload: dict[str, object]
        result: dict[str, object]
        spec = self._spec_provider(job.project_id) if self._spec_provider else None
        if spec is None:
            payload = {
                "decision": "deployment_plan_unknown",
                "reason": "no deployment spec has been synthesized",
                "previewed": False,
                "cost_estimated": False,
            }
            result = {"status": "no_spec"}
        else:
            report = await self._evaluator.evaluate(spec, self._client)
            payload = report.to_payload()
            result = {
                "status": "planned" if report.previewed else "unknown",
                "safe_for_apply": report.safe_for_apply,
                "summary": report.summary(),
            }

        await ledger.append_event(
            project_id=job.project_id,
            cycle=job.cycle,
            job_id=job.id,
            kind=EventKind.DECISION_RECORDED,
            payload=payload,
        )
        return Success(result)
