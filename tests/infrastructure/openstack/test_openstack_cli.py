# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""OpenStackCliAdapter: the self-hosted cloud port over the `openstack` CLI, faked only at
the executor seam."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from vibey.application.engine.models.mutation_not_authorized_error import (
    MutationNotAuthorizedError,
)
from vibey.application.engine.models.scope_provider_mismatch_error import (
    ScopeProviderMismatchError,
)
from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)
from vibey.application.engine.services.interfaces.cloud_plan_preview_port_interface import (
    CloudPlanPreviewPortInterface,
)
from vibey.domain.engine.models.change_action import ChangeAction
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.invalid_stack_name import InvalidStackName
from vibey.infrastructure.engine.models.open_stack_cli_error import OpenStackCliError
from vibey.infrastructure.engine.models.unsupported_heat_topology import UnsupportedHeatTopology
from vibey.infrastructure.engine.services.heat_template_renderer import HeatTemplateRenderer
from vibey.infrastructure.engine.services.interfaces.open_stack_cli_adapter_interface import (
    OpenStackCliAdapterInterface,
)
from vibey.infrastructure.engine.services.open_stack_cli_adapter import OpenStackCliAdapter

AUTH = ("--os-cloud", "cloud-1", "--os-project-id", "proj-1", "--os-region-name", "RegionOne")
SHOW = ("openstack", *AUTH, "stack", "show", "rg-vibey-dev")
PREFLIGHT = ("openstack", "token", "issue", "-f", "value", "-c", "project_id")
NOW = datetime(2026, 9, 22, tzinfo=UTC)
MISSING = (1, "", "Stack not found")
CALLS = ("discover_environment", "execute_plan", "get_resource_status", "delete_resource")


class _ScriptedExecutor:
    """Answers each argv with the next scripted (returncode, stdout, stderr), or raises it.

    When an argv carries `--template FILE`, it reads that file at that moment (the adapter
    deletes it afterwards) into `templates` as (path, parsed JSON).
    """

    def __init__(self, *responses: tuple[int, str, str] | BaseException) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, ...]] = []
        self.templates: list[tuple[Path, dict[str, Any]]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        if "--template" in argv:
            path = Path(argv[argv.index("--template") + 1])
            self.templates.append((path, json.loads(path.read_text())))
        if not self._responses:
            raise AssertionError(f"unscripted command: {argv}")
        response = self._responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return CommandResult(*response)


def _spec(
    *,
    provider: str = "openstack",
    resource_group: str = "rg-vibey-dev",
    iac_provider: str = "heat",
) -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="spec-os-1",
        version="1.0.0",
        target_scope=AzureTargetScope(
            tenant_id="proj-1",
            subscription_id="cloud-1",
            resource_group=resource_group,
            environment="dev",
            region="RegionOne",
            provider=provider,
            tags={"owner": "vibey"},
        ),
        identity=IdentityAuthority("application_credential", "principal-1", ("member",)),
        topology=TopologyConfig("container_app", iac_provider, "m1.small", instances=2),
        recovery_policy=RecoveryPolicy("revision", True, 2),
        verification=VerificationContract(),
        cost_boundary=CostBoundary(100.0, 10.0),
    )


def _consent(spec: DeploymentSpec, *, authorized: bool = True) -> DeploymentConsent:
    return DeploymentConsent(
        consent_id="consent-1",
        target_scope_digest=spec.scope_digest(),
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=authorized,
    )


async def _call(adapter: OpenStackCliAdapter, name: str, spec: DeploymentSpec) -> object:
    scope = spec.target_scope
    arguments: dict[str, tuple[object, ...]] = {
        "discover_environment": (scope,),
        "execute_plan": (spec, _consent(spec)),
        "get_resource_status": (scope, "spec-os-1"),
        "delete_resource": (scope, "spec-os-1", _consent(spec)),
    }
    return await getattr(adapter, name)(*arguments[name])


async def test_discovery_reads_the_token_project_and_stack_resources() -> None:
    executor = _ScriptedExecutor(
        (0, '{"project_id": "p-real"}', ""), (0, '[{"resource_name": "app_0"}]', "")
    )

    result = await OpenStackCliAdapter(executor=executor).discover_environment(_spec().target_scope)

    assert executor.calls == [
        ("openstack", *AUTH, "token", "issue", "-c", "project_id", "-f", "json"),
        ("openstack", *AUTH, "stack", "resource", "list", "rg-vibey-dev", "-f", "json"),
    ]
    assert (result.tenant_id, result.subscription_id) == ("p-real", "cloud-1")
    assert (result.resource_group, result.location) == ("rg-vibey-dev", "RegionOne")
    assert result.existing_resources == ({"resource_name": "app_0"},)


@pytest.mark.parametrize(
    ("token", "listing", "tenant"),
    [
        ((0, '{"project_id": "p-real"}', ""), MISSING, "p-real"),
        ((0, "[]", ""), (0, "{}", ""), "proj-1"),
    ],
)
async def test_discovery_of_a_missing_stack_is_empty(
    token: tuple[int, str, str], listing: tuple[int, str, str], tenant: str
) -> None:
    executor = _ScriptedExecutor(token, listing)

    result = await OpenStackCliAdapter(executor=executor).discover_environment(_spec().target_scope)

    assert (result.tenant_id, result.existing_resources) == (tenant, ())


async def test_execute_plan_creates_a_missing_stack_and_reports_outputs() -> None:
    shown = {
        "id": "stack-1",
        "stack_status": "CREATE_COMPLETE",
        "outputs": [{"output_key": "endpoint", "output_value": {"private": ["10.0.0.5"]}}],
    }
    executor = _ScriptedExecutor(MISSING, (0, "", ""), (0, json.dumps(shown), ""))
    spec = _spec()

    result = await OpenStackCliAdapter(executor=executor).execute_plan(spec, _consent(spec))

    assert executor.calls[0] == (*SHOW, "-c", "id", "-f", "json")
    assert executor.calls[1][7:10] == ("stack", "create", "--template")
    assert executor.calls[1][11:] == ("--wait", "rg-vibey-dev")
    assert executor.calls[2] == (*SHOW, "-f", "json")
    assert (result.deployment_id, result.provisioning_state) == ("stack-1", "Succeeded")
    assert result.outputs == {
        "endpoint": {"private": ["10.0.0.5"]},
        "stack_status": "CREATE_COMPLETE",
    }
    [(path, template)] = executor.templates
    assert template["heat_template_version"] == "2018-08-31"
    assert path.name.startswith("vibey-heat-") and not path.exists()


async def test_execute_plan_updates_an_existing_stack() -> None:
    executor = _ScriptedExecutor(
        (0, '{"id": "stack-1"}', ""),
        (0, "", ""),
        (0, '{"id": "stack-1", "stack_status": "UPDATE_COMPLETE"}', ""),
    )
    spec = _spec()

    result = await OpenStackCliAdapter(executor=executor).execute_plan(spec, _consent(spec))

    assert executor.calls[1][7:9] == ("stack", "update")
    assert result.provisioning_state == "Succeeded"
    assert result.outputs == {"stack_status": "UPDATE_COMPLETE"}


async def test_execute_plan_surfaces_a_failed_create() -> None:
    executor = _ScriptedExecutor(MISSING, (1, "", "CREATE_FAILED: quota exceeded"))
    spec = _spec()

    with pytest.raises(OpenStackCliError, match="CREATE_FAILED"):
        await OpenStackCliAdapter(executor=executor).execute_plan(spec, _consent(spec))

    assert len(executor.calls) == 2
    assert not executor.templates[0][0].exists()


@pytest.mark.parametrize(
    ("shown", "deployment_id", "outputs", "state"),
    [
        ("[]", "", {"stack_status": ""}, "Unknown"),
        (
            '{"id": "stack-1", "stack_status": "CREATE_COMPLETE",'
            ' "outputs": ["junk", {"no_key": 1}]}',
            "stack-1",
            {"stack_status": "CREATE_COMPLETE"},
            "Succeeded",
        ),
    ],
)
async def test_execute_plan_tolerates_malformed_show_output(
    shown: str, deployment_id: str, outputs: dict[str, object], state: str
) -> None:
    executor = _ScriptedExecutor((0, '{"id": "stack-1"}', ""), (0, "", ""), (0, shown, ""))
    spec = _spec()

    result = await OpenStackCliAdapter(executor=executor).execute_plan(spec, _consent(spec))

    assert (result.deployment_id, result.outputs) == (deployment_id, outputs)
    assert result.provisioning_state == state


async def test_mutations_are_refused_without_digest_bound_consent() -> None:
    spec = _spec()
    executor = _ScriptedExecutor()
    adapter = OpenStackCliAdapter(executor=executor)
    stale = DeploymentConsent(
        consent_id="c",
        target_scope_digest="a-different-digest",
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )

    for consent in (stale, _consent(spec, authorized=False)):
        with pytest.raises(MutationNotAuthorizedError):
            await adapter.execute_plan(spec, consent)
    with pytest.raises(MutationNotAuthorizedError):
        await adapter.delete_resource(spec.target_scope, "spec-os-1", stale)

    assert executor.calls == []


@pytest.mark.parametrize("name", CALLS)
async def test_every_method_refuses_a_scope_for_another_provider(name: str) -> None:
    executor = _ScriptedExecutor()

    with pytest.raises(ScopeProviderMismatchError, match="'openstack' only; this scope is 'azure'"):
        await _call(OpenStackCliAdapter(executor=executor), name, _spec(provider="azure"))

    assert executor.calls == []


@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize("resource_group", ["9 bad", "--os-cloud=other", ""])
async def test_an_invalid_stack_name_is_refused_before_any_command(
    name: str, resource_group: str
) -> None:
    executor = _ScriptedExecutor()

    with pytest.raises(InvalidStackName, match="is not a Heat stack name"):
        await _call(
            OpenStackCliAdapter(executor=executor), name, _spec(resource_group=resource_group)
        )

    assert executor.calls == []


async def test_unsupported_topology_is_refused_before_any_command() -> None:
    executor = _ScriptedExecutor()

    with pytest.raises(UnsupportedHeatTopology):
        await _call(
            OpenStackCliAdapter(executor=executor), "execute_plan", _spec(iac_provider="bicep")
        )

    assert executor.calls == []


@pytest.mark.parametrize(
    ("stack_status", "state", "health"),
    [
        ("CREATE_COMPLETE", "Succeeded", "Healthy"),
        ("UPDATE_COMPLETE", "Succeeded", "Healthy"),
        ("CREATE_IN_PROGRESS", "Running", "Degraded"),
        ("UPDATE_FAILED", "Failed", "Degraded"),
        ("ROLLBACK_COMPLETE", "Failed", "Degraded"),
        ("DELETE_COMPLETE", "Unknown", "Degraded"),
    ],
)
async def test_status_maps_heat_states(stack_status: str, state: str, health: str) -> None:
    shown = json.dumps({"id": "s", "stack_status": stack_status})
    executor = _ScriptedExecutor((0, shown, ""))

    status = await OpenStackCliAdapter(executor=executor).get_resource_status(
        _spec().target_scope, "spec-os-1"
    )

    assert executor.calls == [(*SHOW, "-c", "id", "-c", "stack_status", "-f", "json")]
    assert status.resource_id == "spec-os-1"
    assert (status.provisioning_state, status.health_state) == (state, health)


@pytest.mark.parametrize("stdout", ["{}", "", "[]"])
async def test_status_of_an_empty_answer_is_unknown(stdout: str) -> None:
    executor = _ScriptedExecutor((0, stdout, ""))

    status = await OpenStackCliAdapter(executor=executor).get_resource_status(
        _spec().target_scope, "spec-os-1"
    )

    assert (status.provisioning_state, status.health_state) == ("Unknown", "Degraded")


@pytest.mark.parametrize(
    "answer",
    [(0, "", ""), (1, "Stack not found: rg-vibey-dev\n", "Unable to delete 1 of the 1 stacks.")],
)
async def test_delete_succeeds_for_a_deleted_or_already_gone_stack(
    answer: tuple[int, str, str],
) -> None:
    executor = _ScriptedExecutor(answer)

    await _call(OpenStackCliAdapter(executor=executor), "delete_resource", _spec())

    assert executor.calls[0][7:] == ("stack", "delete", "--yes", "--wait", "rg-vibey-dev")


async def test_delete_failure_raises() -> None:
    executor = _ScriptedExecutor((1, "", "Forbidden: policy does not allow stack delete"))

    with pytest.raises(OpenStackCliError, match="Forbidden"):
        await _call(OpenStackCliAdapter(executor=executor), "delete_resource", _spec())


async def test_failures_surface_argv_and_stderr_but_never_stdout() -> None:
    stderr = "The request you have made requires authentication. (HTTP 401)"
    executor = _ScriptedExecutor((1, "secret-stdout", stderr))

    with pytest.raises(OpenStackCliError) as caught:
        await OpenStackCliAdapter(executor=executor).discover_environment(_spec().target_scope)

    argv = ("openstack", *AUTH, "token", "issue", "-c", "project_id", "-f", "json")
    assert str(caught.value) == " ".join(argv) + " failed: " + stderr
    assert (caught.value.argv, caught.value.stderr) == (argv, stderr)
    assert str(OpenStackCliError(("openstack", "x"), "e" * 600)) == (
        "openstack x failed: " + "e" * 500
    )


@pytest.mark.parametrize(
    ("answer", "ready"),
    [
        ((0, "proj-1\n", ""), True),
        ((1, "", "Missing value auth-url required for auth plugin password"), False),
        (FileNotFoundError(2, "No such file or directory", "openstack"), False),
    ],
)
async def test_preflight_reports_readiness(
    answer: tuple[int, str, str] | BaseException, ready: bool
) -> None:
    executor = _ScriptedExecutor(answer)

    assert await OpenStackCliAdapter(executor=executor).preflight() is ready
    assert executor.calls == [PREFLIGHT]


@pytest.mark.parametrize("given_renderer", [True, False])
async def test_the_template_comes_from_the_renderer(given_renderer: bool) -> None:
    executor = _ScriptedExecutor(MISSING, (0, "", ""), (0, "{}", ""))
    image = "registry.local/app:1"
    adapter = (
        OpenStackCliAdapter(executor=executor, renderer=HeatTemplateRenderer(image=image))
        if given_renderer
        else OpenStackCliAdapter(executor=executor, image=image)
    )

    await _call(adapter, "execute_plan", _spec())

    assert executor.templates[0][1]["parameters"]["image"]["default"] == image


def test_the_adapter_satisfies_the_cloud_port() -> None:
    adapter = OpenStackCliAdapter()

    assert isinstance(adapter, OpenStackCliAdapterInterface)
    assert isinstance(adapter, CloudClientPortInterface)
    assert OpenStackCliAdapter.PROVIDER == "openstack"
    assert OpenStackCliAdapter.PREFLIGHT_ARGV == PREFLIGHT
    assert "openstack token issue" in OpenStackCliAdapter.LOGIN_HINT


async def test_a_consent_for_one_region_is_refused_in_another() -> None:
    approved = _spec()
    moved = replace(approved, target_scope=replace(approved.target_scope, region="RegionTwo"))
    consent = _consent(approved)
    executor = _ScriptedExecutor()
    adapter = OpenStackCliAdapter(executor=executor)

    with pytest.raises(MutationNotAuthorizedError):
        await adapter.execute_plan(moved, consent)
    with pytest.raises(MutationNotAuthorizedError):
        await adapter.delete_resource(moved.target_scope, "spec-os-1", consent)

    assert executor.calls == []


# --- preview_plan (#508) ---

_LIST = ("openstack", *AUTH, "stack", "resource", "list", "rg-vibey-dev", "-f", "json")


def test_the_adapter_declares_the_preview_port() -> None:
    assert isinstance(OpenStackCliAdapter(), CloudPlanPreviewPortInterface)


@pytest.mark.parametrize(
    "listing",
    [
        (1, "", "Stack not found: rg-vibey-dev"),
        (0, "{}", ""),
        (0, "", ""),
    ],
)
async def test_preview_of_a_first_deploy_creates_every_rendered_resource(
    listing: tuple[int, str, str],
) -> None:
    executor = _ScriptedExecutor(listing)

    changes = await OpenStackCliAdapter(executor=executor).preview_plan(_spec())

    assert executor.calls == [_LIST]
    assert [(c.resource_id, c.resource_type, c.action) for c in changes] == [
        ("rg-vibey-dev/app_0", "OS::Zun::Container", ChangeAction.CREATE),
        ("rg-vibey-dev/app_1", "OS::Zun::Container", ChangeAction.CREATE),
        ("rg-vibey-dev/ingress", "OS::Neutron::SecurityGroup", ChangeAction.CREATE),
    ]
    assert changes[0].details == {"stack": "rg-vibey-dev", "resource_name": "app_0"}


async def test_preview_modifies_what_exists_and_deletes_what_is_no_longer_wanted() -> None:
    rows = [
        {"resource_name": "app_0", "resource_type": "OS::Zun::Container"},
        {"resource_name": "app_9", "resource_type": "OS::Zun::Container"},
        {"resource_name": "old"},
        {"physical_resource_id": "nameless"},
        "not-a-row",
    ]
    executor = _ScriptedExecutor((0, json.dumps(rows), ""))

    changes = await OpenStackCliAdapter(executor=executor).preview_plan(_spec())

    assert [(c.resource_id.removeprefix("rg-vibey-dev/"), c.action) for c in changes] == [
        ("app_0", ChangeAction.MODIFY),
        ("app_1", ChangeAction.CREATE),
        ("ingress", ChangeAction.CREATE),
        ("app_9", ChangeAction.DELETE),
        ("old", ChangeAction.DELETE),
    ]
    assert changes[-1].resource_type == ""
    assert all(c.estimated_monthly_cost_usd == 0.0 for c in changes)


async def test_preview_surfaces_a_failed_listing() -> None:
    executor = _ScriptedExecutor((1, "", "Forbidden"))

    with pytest.raises(OpenStackCliError, match="Forbidden"):
        await OpenStackCliAdapter(executor=executor).preview_plan(_spec())


@pytest.mark.parametrize(
    ("spec", "error"),
    [
        (_spec(provider="azure"), ScopeProviderMismatchError),
        (_spec(resource_group="1-bad"), InvalidStackName),
        (_spec(iac_provider="bicep"), UnsupportedHeatTopology),
    ],
)
async def test_preview_refuses_before_any_command(
    spec: DeploymentSpec, error: type[Exception]
) -> None:
    executor = _ScriptedExecutor()

    with pytest.raises(error):
        await OpenStackCliAdapter(executor=executor).preview_plan(spec)

    assert executor.calls == []
