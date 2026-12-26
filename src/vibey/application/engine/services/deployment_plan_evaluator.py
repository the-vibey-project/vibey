# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Join the cloud's preview to the domain's judgement of a change set (#507)."""

from vibey.application.engine.services.deployment_plan_report import DeploymentPlanReport
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.application.engine.services.interfaces.deployment_plan_evaluator_interface import (
    DeploymentPlanEvaluatorInterface,
)
from vibey.domain.engine.services.deployment import Deployment
from vibey.domain.engine.services.deployment_spec import DeploymentSpec


class DeploymentPlanEvaluator(DeploymentPlanEvaluatorInterface):
    """Read-only and stateless; a client error propagates."""

    async def evaluate(
        self, spec: DeploymentSpec, client: CloudClientPortInterface
    ) -> DeploymentPlanReport:
        discovery = await client.discover_environment(spec.target_scope)
        evaluation = None
        reason = f"the {type(client).__name__} cloud client cannot preview a plan"
        if isinstance(client, CloudPlanPreviewPortInterface):
            changes = await client.preview_plan(spec)
            evaluation = Deployment.evaluate_iac_plan(changes, spec.cost_boundary)
            reason = ""
        return DeploymentPlanReport(
            spec_id=spec.spec_id,
            scope_digest=spec.scope_digest(),
            provider=spec.target_scope.provider,
            existing_resources=len(discovery.existing_resources),
            previewed=evaluation is not None,
            evaluation=evaluation,
            reason=reason,
        )
