# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fakes for the deployment stage set's ports."""

from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.models.deploy_step import DeployStep
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.services.in_memory_azure_client_adapter import (
    InMemoryAzureClientAdapter,
)


class FaultyCloudClient:
    """The production in-memory cloud, so consent is really checked, with failures on cue."""

    def __init__(
        self,
        inner: CloudClientPortInterface | None = None,
        *,
        fail_at: DeployStep | None = None,
        failure: BaseException | None = None,
        degrade_at_verify: bool = False,
    ) -> None:
        self._inner = inner or InMemoryAzureClientAdapter()
        self._fail_at = fail_at
        self._failure = failure
        self._degrade_at_verify = degrade_at_verify
        self.steps_run: list[DeployStep] = []
        self.deleted_resources: list[str] = []

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        self._run(DeployStep.DISCOVER)
        return await self._inner.discover_environment(scope)

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        self._run(DeployStep.APPLY)
        return await self._inner.execute_plan(spec, consent)

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        self._run(DeployStep.VERIFY)
        if self._degrade_at_verify:
            return AzureResourceStatus(resource_id, "Failed", "Degraded")
        return await self._inner.get_resource_status(scope, resource_id)

    async def delete_resource(
        self, scope: AzureTargetScope, resource_id: str, consent: DeploymentConsent
    ) -> None:
        await self._inner.delete_resource(scope, resource_id, consent)
        self.deleted_resources.append(resource_id)

    async def preview_plan(self, spec: DeploymentSpec) -> Sequence[NormalizedResourceChange]:
        self._run(DeployStep.PLAN)
        if not isinstance(self._inner, CloudPlanPreviewPortInterface):
            raise TypeError(f"{type(self._inner).__name__} cannot preview a plan")
        return await self._inner.preview_plan(spec)

    async def preview_plan(self, spec: DeploymentSpec) -> Sequence[NormalizedResourceChange]:
        self._run(DeployStep.PLAN)
        if not isinstance(self._inner, CloudPlanPreviewPortInterface):
            raise TypeError(f"{type(self._inner).__name__} cannot preview a plan")
        return await self._inner.preview_plan(spec)

    async def preview_plan(self, spec: DeploymentSpec) -> Sequence[NormalizedResourceChange]:
        self._run(DeployStep.PLAN)
        if not isinstance(self._inner, CloudPlanPreviewPortInterface):
            raise TypeError(f"{type(self._inner).__name__} cannot preview a plan")
        return await self._inner.preview_plan(spec)

    async def preview_plan(self, spec: DeploymentSpec) -> Sequence[NormalizedResourceChange]:
        self._run(DeployStep.PLAN)
        if not isinstance(self._inner, CloudPlanPreviewPortInterface):
            raise TypeError(f"{type(self._inner).__name__} cannot preview a plan")
        return await self._inner.preview_plan(spec)

    def _run(self, step: DeployStep) -> None:
        self.steps_run.append(step)
        if step is self._fail_at:
            raise self._failure or RuntimeError(f"cloud failure at {step}")


class InMemoryDeploymentStateStore:
    """The spec and consent stores, plus the sync loaders bootstrap passes as callables."""

    def __init__(self) -> None:
        self._specs: dict[UUID, DeploymentSpec] = {}
        self._consents: dict[UUID, DeploymentConsent] = {}
        self.saved_specs: list[DeploymentSpec] = []
        self.saved_consents: list[DeploymentConsent] = []

    async def save_spec(self, project_id: UUID, spec: DeploymentSpec) -> None:
        self._specs[project_id] = spec
        self.saved_specs.append(spec)

    async def save_consent(self, project_id: UUID, consent: DeploymentConsent) -> None:
        self._consents[project_id] = consent
        self.saved_consents.append(consent)

    def load_spec(self, project_id: UUID) -> DeploymentSpec | None:
        return self._specs.get(project_id)

    def load_consent(self, project_id: UUID) -> DeploymentConsent | None:
        return self._consents.get(project_id)
