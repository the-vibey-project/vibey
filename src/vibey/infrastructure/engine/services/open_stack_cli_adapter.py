# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from vibey.application.engine.models.azure_discovery_result import AzureDiscoveryResult
from vibey.application.engine.models.azure_execution_result import AzureExecutionResult
from vibey.application.engine.models.azure_resource_status import AzureResourceStatus
from vibey.application.engine.models.mutation_not_authorized_error import (
    MutationNotAuthorizedError,
)
from vibey.application.engine.models.scope_provider_mismatch_error import (
    ScopeProviderMismatchError,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.models.heat import Heat
from vibey.infrastructure.engine.models.invalid_stack_name import InvalidStackName
from vibey.infrastructure.engine.models.open_stack_cli_error import OpenStackCliError
from vibey.infrastructure.engine.services.heat_template_renderer import HeatTemplateRenderer
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.heat_template_renderer_interface import (
    HeatTemplateRendererInterface,
)
from vibey.infrastructure.engine.services.interfaces.open_stack_cli_adapter_interface import (
    OpenStackCliAdapterInterface,
)
from vibey.infrastructure.engine.services.open_stack_cli_subprocess_executor import (
    OpenStackCliSubprocessExecutor,
)


class OpenStackCliAdapter(OpenStackCliAdapterInterface):
    """The real cloud port over the `openstack` CLI and Heat (sub-doctrine 8.b).

    Never a default: bootstrap keeps the in-memory adapter unless a caller passes this one.
    Every refusal (provider, consent, stack name, topology) happens before any command, and
    consent is re-verified here, at the last boundary before real infrastructure changes.

    The scope maps onto options given on every call, so what is mutated is the scope the
    consent names and never whatever the ambient `OS_CLOUD` points at: `subscription_id` is
    the clouds.yaml entry, `tenant_id` the Keystone project, `region` the region, and
    `resource_group` the Heat stack name.
    """

    PROVIDER: ClassVar[str] = "openstack"
    PREFLIGHT_ARGV: ClassVar[tuple[str, ...]] = (
        "openstack",
        "token",
        "issue",
        "-f",
        "value",
        "-c",
        "project_id",
    )
    LOGIN_HINT: ClassVar[str] = (
        "OpenStack credentials: a clouds.yaml entry selected by OS_CLOUD so that "
        "`openstack token issue` succeeds (each deployment's subscription_id names its "
        "clouds.yaml entry)"
    )
    STACK_NAME: ClassVar[re.Pattern[str]] = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,254}")

    def __init__(
        self,
        *,
        executor: CommandExecutorInterface | None = None,
        renderer: HeatTemplateRendererInterface | None = None,
        image: str = Heat.DEFAULT_IMAGE,
    ) -> None:
        self._executor = executor or OpenStackCliSubprocessExecutor()
        self._renderer = renderer if renderer is not None else HeatTemplateRenderer(image=image)

    async def discover_environment(self, scope: AzureTargetScope) -> AzureDiscoveryResult:
        self._require_provider(scope)
        stack = self._stack_name(scope)
        token = await self._json(
            self._argv(scope, "token", "issue", "-c", "project_id", "-f", "json")
        )
        try:
            resources = await self._json(
                self._argv(scope, "stack", "resource", "list", stack, "-f", "json")
            )
        except OpenStackCliError:
            # A stack that does not exist yet is a valid first-deploy discovery.
            resources = []
        project_id = token.get("project_id") if isinstance(token, dict) else None
        return AzureDiscoveryResult(
            tenant_id=str(project_id or scope.tenant_id),
            subscription_id=scope.subscription_id,
            resource_group=scope.resource_group,
            location=scope.region,
            existing_resources=tuple(resources) if isinstance(resources, list) else (),
        )

    async def execute_plan(
        self, spec: DeploymentSpec, consent: DeploymentConsent
    ) -> AzureExecutionResult:
        scope = spec.target_scope
        self._require_provider(scope)
        self._require_consent(spec.scope_digest(), consent)
        stack = self._stack_name(scope)
        template = self._renderer.render(spec)

        # Create-or-update, so a replayed job updates rather than failing to create.
        found = await self._executor.execute(
            self._argv(scope, "stack", "show", stack, "-c", "id", "-f", "json")
        )
        verb = "update" if found.returncode == 0 else "create"
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", prefix="vibey-heat-", delete=False
        ) as handle:
            json.dump(template, handle)
            template_path = Path(handle.name)
        try:
            await self._checked(
                self._argv(scope, "stack", verb, "--template", str(template_path), "--wait", stack)
            )
        finally:
            template_path.unlink(missing_ok=True)

        # `create` and `update` print a short view without outputs, so read the stack.
        answer = await self._json(self._argv(scope, "stack", "show", stack, "-f", "json"))
        shown = answer if isinstance(answer, dict) else {}
        raw = str(shown.get("stack_status", ""))
        outputs: dict[str, object] = {
            str(item["output_key"]): item.get("output_value")
            for item in shown.get("outputs") or []
            if isinstance(item, dict) and "output_key" in item
        }
        outputs["stack_status"] = raw
        return AzureExecutionResult(
            deployment_id=str(shown.get("id", "")),
            provisioning_state=self.stack_state(raw),
            outputs=outputs,
            applied_at=datetime.now(UTC),
        )

    async def get_resource_status(
        self, scope: AzureTargetScope, resource_id: str
    ) -> AzureResourceStatus:
        # The stack is OpenStack's unit, so its status answers for the resource.
        self._require_provider(scope)
        stack = self._stack_name(scope)
        shown = await self._json(
            self._argv(
                scope, "stack", "show", stack, "-c", "id", "-c", "stack_status", "-f", "json"
            )
        )
        raw = str(shown.get("stack_status", "")) if isinstance(shown, dict) else ""
        state = self.stack_state(raw)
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
        argv = self._argv(scope, "stack", "delete", "--yes", "--wait", self._stack_name(scope))
        result = await self._executor.execute(argv)
        # Deleting a stack that is already gone succeeds: the job is replayable.
        if result.returncode != 0 and "stack not found" not in (
            (result.stdout + result.stderr).lower()
        ):
            raise OpenStackCliError(argv, result.stderr)

    async def preview_plan(self, spec: DeploymentSpec) -> tuple[NormalizedResourceChange, ...]:
        """What `execute_plan` would change: the rendered template's resources against the
        stack's. Nothing is mutated and no consent is read. A resource in both is `MODIFY`,
        because whether it changes is Heat's decision and is not claimed here."""
        scope = spec.target_scope
        self._require_provider(scope)
        stack = self._stack_name(scope)
        desired = self._renderer.render(spec)["resources"]

        argv = self._argv(scope, "stack", "resource", "list", stack, "-f", "json")
        result = await self._executor.execute(argv)
        rows: Any = []
        if result.returncode == 0:
            rows = json.loads(result.stdout) if result.stdout.strip() else []
        elif "stack not found" not in (result.stdout + result.stderr).lower():
            raise OpenStackCliError(argv, result.stderr)
        existing = {
            str(row["resource_name"]): str(row.get("resource_type", ""))
            for row in (rows if isinstance(rows, list) else [])
            if isinstance(row, dict) and "resource_name" in row
        }

        planned = [
            (
                name,
                str(desired[name]["type"]),
                ChangeAction.MODIFY if name in existing else ChangeAction.CREATE,
            )
            for name in sorted(desired)
        ]
        planned += [
            (name, existing[name], ChangeAction.DELETE)
            for name in sorted(set(existing) - set(desired))
        ]
        return tuple(
            NormalizedResourceChange(
                resource_id=f"{stack}/{name}",
                resource_type=resource_type,
                action=action,
                details={"stack": stack, "resource_name": name},
            )
            for name, resource_type, action in planned
        )

    async def preflight(self) -> bool:
        try:
            result = await self._executor.execute(self.PREFLIGHT_ARGV)
        except OSError:
            return False
        return result.returncode == 0

    @staticmethod
    def stack_state(stack_status: str) -> str:
        if stack_status in ("CREATE_COMPLETE", "UPDATE_COMPLETE"):
            return "Succeeded"
        if stack_status.endswith("_IN_PROGRESS"):
            return "Running"
        if stack_status.endswith("_FAILED") or stack_status == "ROLLBACK_COMPLETE":
            return "Failed"
        return "Unknown"

    def _argv(self, scope: AzureTargetScope, *tail: str) -> tuple[str, ...]:
        return (
            "openstack",
            "--os-cloud",
            scope.subscription_id,
            "--os-project-id",
            scope.tenant_id,
            "--os-region-name",
            scope.region,
            *tail,
        )

    async def _checked(self, argv: tuple[str, ...]) -> str:
        result = await self._executor.execute(argv)
        if result.returncode != 0:
            raise OpenStackCliError(argv, result.stderr)
        return result.stdout

    async def _json(self, argv: tuple[str, ...]) -> Any:
        stdout = await self._checked(argv)
        return json.loads(stdout) if stdout.strip() else {}

    def _require_provider(self, scope: AzureTargetScope) -> None:
        if scope.provider != self.PROVIDER:
            raise ScopeProviderMismatchError(
                f"the openstack adapter deploys provider {self.PROVIDER!r} only; "
                f"this scope is {scope.provider!r}"
            )

    def _require_consent(self, digest: str, consent: DeploymentConsent) -> None:
        if not consent.explicit_mutation_authorized or consent.target_scope_digest != digest:
            raise MutationNotAuthorizedError(
                "mutation refused: consent is missing, unauthorized, or bound to a "
                "different target scope digest"
            )

    def _stack_name(self, scope: AzureTargetScope) -> str:
        if not self.STACK_NAME.fullmatch(scope.resource_group):
            raise InvalidStackName(
                f"resource_group {scope.resource_group!r} is not a Heat stack name: it must "
                "start with a letter and hold only letters, digits, '_', '.' and '-' "
                "(at most 255 characters)"
            )
        return scope.resource_group
