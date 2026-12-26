# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.models.scope_provider_mismatch_error import (
    ScopeProviderMismatchError,
)
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.models.az_cli_error import AzCliError
from vibey.infrastructure.engine.models.mutation_not_authorized import MutationNotAuthorized
from vibey.infrastructure.engine.services.az_cli_subprocess_executor import AzCliSubprocessExecutor
from vibey.infrastructure.engine.services.iac_validator import IacValidator
from vibey.infrastructure.engine.services.interfaces.az_cli_client_adapter_interface import (
    AzCliClientAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.unsupported_topology import UnsupportedTopology


class AzCliClientAdapter(AzCliClientAdapterInterface):
    PROVIDER: ClassVar[str] = "azure"  # the only cloud this adapter may act on
    PREFLIGHT_ARGV: ClassVar[tuple[str, ...]] = ("az", "account", "show", "-o", "none")
    LOGIN_HINT: ClassVar[str] = "a logged-in Azure CLI: run `az login` first"

    def __init__(
        self,
        *,
        executor: CommandExecutorInterface | None = None,
        image: str = UnsupportedTopology.DEFAULT_IMAGE,
    ) -> None:
        self._executor = executor or AzCliSubprocessExecutor()
        self._image = image

    @property
    def executor(self) -> CommandExecutorInterface:
        """What every `az` call goes through."""
        return self._executor

    async def preflight(self) -> bool:
        """Whether `az` is installed and logged in, asked before a worker is trusted to real
        infrastructure. A missing binary reaches here as an OSError and means not ready."""
        try:
            result = await self._executor.execute(self.PREFLIGHT_ARGV)
        except OSError:
            return False
        return result.returncode == 0

    async def _az_json(self, *args: str) -> Any:
        argv = ("az", *args, "-o", "json")
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise AzCliError(argv, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else {}

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        self._require_provider(scope)
        account = await self._az_json("account", "show", "--subscription", scope.subscription_id)
        try:
            resources = await self._az_json(
                "resource",
                "list",
                "--resource-group",
                scope.resource_group,
                "--subscription",
                scope.subscription_id,
            )
        except AzCliError:
            # A resource group that does not exist yet is a valid discovery
            # result for a first deployment, not an error.
            resources = []
        return AzureDiscoveryResult(
            tenant_id=str(account.get("tenantId", scope.tenant_id)),
            subscription_id=scope.subscription_id,
            resource_group=scope.resource_group,
            location=scope.region,
            existing_resources=tuple(resources) if isinstance(resources, list) else (),
        )

    def _require_provider(self, scope: AzureTargetScope) -> None:
        if scope.provider != self.PROVIDER:
            raise ScopeProviderMismatchError(
                f"the az adapter deploys provider {self.PROVIDER!r} only; "
                f"this scope is {scope.provider!r}"
            )

    def _require_consent(self, spec_or_scope_digest: str, consent: DeploymentConsent) -> None:
        if (
            not consent.explicit_mutation_authorized
            or consent.target_scope_digest != spec_or_scope_digest
        ):
            raise MutationNotAuthorized(
                "mutation refused: consent is missing, unauthorized, or bound to a "
                "different target scope digest"
            )

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        self._require_provider(spec.target_scope)
        self._require_consent(spec.scope_digest(), consent)
        scope = spec.target_scope

        await self._az_json(
            "group",
            "create",
            "--name",
            scope.resource_group,
            "--location",
            scope.region,
            "--subscription",
            scope.subscription_id,
        )

        template = UnsupportedTopology.render_template(spec, image=self._image)
        deployment = await self._deployment_group(spec, template, "create")

        properties = deployment.get("properties", {}) if isinstance(deployment, dict) else {}
        return AzureExecutionResult(
            deployment_id=str(deployment.get("id", "")) if isinstance(deployment, dict) else "",
            provisioning_state=str(properties.get("provisioningState", "Unknown")),
            outputs=properties.get("outputs", {}) or {},
            applied_at=datetime.now(UTC),
        )

    async def preview_plan(self, spec: DeploymentSpec) -> tuple[NormalizedResourceChange, ...]:
        """What `execute_plan` would change, by ARM what-if. It creates nothing: what-if fails
        on a resource group that does not exist, so a first deploy is every rendered resource
        as a create, normalized by the same `IacValidator`."""
        self._require_provider(spec.target_scope)
        template = UnsupportedTopology.render_template(spec, image=self._image)
        scope = spec.target_scope
        exists = await self._az_json(
            "group",
            "exists",
            "--name",
            scope.resource_group,
            "--subscription",
            scope.subscription_id,
        )
        if exists is not True:
            group = f"/subscriptions/{scope.subscription_id}/resourceGroups/{scope.resource_group}"
            answer: Any = {
                "changes": [
                    {
                        "resourceId": f"{group}/providers/{resource['type']}/{resource['name']}",
                        "changeType": "Create",
                    }
                    for resource in template["resources"]
                ]
            }
        else:
            answer = await self._deployment_group(spec, template, "what-if", "--no-pretty-print")
        changes = IacValidator().normalize_arm_what_if(answer if isinstance(answer, dict) else {})
        return tuple(changes)

    async def _deployment_group(
        self, spec: DeploymentSpec, template: dict[str, Any], verb: str, *flags: str
    ) -> Any:
        """`az deployment group VERB` on the template, written to a file that is always removed."""
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", prefix="vibey-arm-", delete=False
        ) as handle:
            json.dump(template, handle)
            template_path = Path(handle.name)
        try:
            return await self._az_json(
                "deployment",
                "group",
                verb,
                "--resource-group",
                spec.target_scope.resource_group,
                "--subscription",
                spec.target_scope.subscription_id,
                "--name",
                f"vibey-{spec.spec_id[:40]}",
                "--template-file",
                str(template_path),
                *flags,
            )
        finally:
            template_path.unlink(missing_ok=True)

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        self._require_provider(scope)
        resource = await self._az_json(
            "resource", "show", "--ids", resource_id, "--subscription", scope.subscription_id
        )
        properties = resource.get("properties", {}) if isinstance(resource, dict) else {}
        state = str(properties.get("provisioningState", "Unknown"))
        return AzureResourceStatus(
            resource_id=resource_id,
            provisioning_state=state,
            health_state="Healthy" if state == "Succeeded" else "Degraded",
        )

    async def delete_resource(
        self, scope: AzureTargetScope, resource_id: str, consent: DeploymentConsent
    ) -> None:
        self._require_provider(scope)
        self._require_consent(scope.digest(), consent)
        await self._az_json(
            "resource", "delete", "--ids", resource_id, "--subscription", scope.subscription_id
        )
