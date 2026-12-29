# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""AzCliClientAdapter and the ARM renderer: the real Azure path, faked at
the subprocess boundary. Live execution requires `az login` and a real
subscription; everything up to that boundary is verified here."""

import asyncio
import json
import os
import re
import stat
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fakes.process import ScriptedCommandExecutor
from vibey.application.engine.models.scope_provider_mismatch_error import (
    ScopeProviderMismatchError,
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
from vibey.infrastructure.engine.models.az_cli import AzCli
from vibey.infrastructure.engine.models.az_cli_error import AzCliError
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.mutation_not_authorized import MutationNotAuthorized
from vibey.infrastructure.engine.services.az_cli_client_adapter import AzCliClientAdapter
from vibey.infrastructure.engine.services.az_cli_subprocess_executor import AzCliSubprocessExecutor
from vibey.infrastructure.engine.services.interfaces.az_cli_subprocess_executor_interface import (
    AzCliSubprocessExecutorInterface,
)
from vibey.infrastructure.engine.services.unsupported_topology import UnsupportedTopology

NOW = datetime(2026, 8, 19, tzinfo=UTC)


def _spec(*, service_type: str = "container_app", ingress: bool = True) -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="spec-az-1",
        version="1.0.0",
        target_scope=AzureTargetScope(
            tenant_id="tenant-123",
            subscription_id="sub-456",
            resource_group="rg-vibey-dev",
            environment="dev",
            region="eastus",
            provider="azure",
            tags={"owner": "vibey"},
        ),
        identity=IdentityAuthority(
            identity_type="workload_identity_oidc",
            principal_id="principal-789",
            approved_roles=("Contributor",),
        ),
        topology=TopologyConfig(
            service_type=service_type,
            iac_provider="bicep",
            sku="Standard_B1s",
            instances=2,
            ingress_enabled=ingress,
            tls_enabled=True,
        ),
        recovery_policy=RecoveryPolicy(
            progressive_exposure="revision",
            auto_rollback_on_health_failure=True,
            max_rollback_attempts=2,
        ),
        verification=VerificationContract(
            health_endpoint="/health",
            smoke_tests=(),
            bake_window_seconds=60,
        ),
        cost_boundary=CostBoundary(
            max_monthly_budget_usd=100.0,
            max_deployment_cost_usd=10.0,
        ),
    )


def _consent(spec: DeploymentSpec, *, authorized: bool = True) -> DeploymentConsent:
    return DeploymentConsent(
        consent_id="consent-1",
        target_scope_digest=spec.scope_digest(),
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=authorized,
    )


def FakeExecutor(
    responses: dict[str, tuple[int, str, str]] | None = None,
) -> ScriptedCommandExecutor:
    """Canned az responses keyed by subcommand; every other call answers `{}`."""
    return ScriptedCommandExecutor(
        {("az", *key.split()): CommandResult(*value) for key, value in (responses or {}).items()},
        default=CommandResult(0, "{}", ""),
    )


# ── the ARM renderer ─────────────────────────────────────────────────────────


def test_render_template_shapes_a_container_app_from_the_spec() -> None:
    template = UnsupportedTopology.render_template(_spec())

    env, app = template["resources"]
    assert env["type"] == "Microsoft.App/managedEnvironments"
    assert app["type"] == "Microsoft.App/containerApps"
    assert env["location"] == app["location"] == "eastus"
    assert app["tags"] == {"owner": "vibey"}
    assert app["properties"]["template"]["scale"]["minReplicas"] == 2
    ingress = app["properties"]["configuration"]["ingress"]
    assert ingress["external"] is True
    assert ingress["allowInsecure"] is False  # tls_enabled
    assert template["parameters"]["image"]["defaultValue"] == UnsupportedTopology.DEFAULT_IMAGE


def test_render_template_without_ingress_and_with_custom_image() -> None:
    template = UnsupportedTopology.render_template(
        _spec(ingress=False), image="example.azurecr.io/app:1"
    )

    _, app = template["resources"]
    assert app["properties"]["configuration"]["ingress"] is None
    assert template["parameters"]["image"]["defaultValue"] == "example.azurecr.io/app:1"


def test_render_template_refuses_unknown_topologies() -> None:
    with pytest.raises(UnsupportedTopology):
        UnsupportedTopology.render_template(_spec(service_type="kubernetes_fleet"))


# ── the adapter ──────────────────────────────────────────────────────────────


async def test_discovery_reads_account_and_resources() -> None:
    executor = FakeExecutor(
        {
            "account show": (0, json.dumps({"tenantId": "tenant-real"}), ""),
            "resource list": (0, json.dumps([{"id": "res-1"}]), ""),
        }
    )
    adapter = AzCliClientAdapter(executor=executor)

    result = await adapter.discover_environment(_spec().target_scope)

    assert result.tenant_id == "tenant-real"
    assert result.existing_resources == ({"id": "res-1"},)
    assert all(argv[0] == "az" and argv[-2:] == ("-o", "json") for argv in executor.calls)


async def test_discovery_treats_a_missing_resource_group_as_empty() -> None:
    executor = FakeExecutor(
        {
            "account show": (0, "{}", ""),
            "resource list": (1, "", "ResourceGroupNotFound"),
        }
    )
    adapter = AzCliClientAdapter(executor=executor)

    result = await adapter.discover_environment(_spec().target_scope)

    assert result.existing_resources == ()


async def test_execute_plan_deploys_the_rendered_template_with_consent() -> None:
    spec = _spec()
    deployment = {
        "id": "/subscriptions/sub-456/deployments/vibey-spec-az-1",
        "properties": {"provisioningState": "Succeeded", "outputs": {"appName": {"value": "x"}}},
    }
    executor = FakeExecutor(
        {
            "group create": (0, "{}", ""),
            "deployment group": (0, json.dumps(deployment), ""),
        }
    )
    adapter = AzCliClientAdapter(executor=executor)

    result = await adapter.execute_plan(spec, _consent(spec))

    assert result.provisioning_state == "Succeeded"
    assert result.deployment_id.endswith("vibey-spec-az-1")
    deploy_argv = next(a for a in executor.calls if a[1] == "deployment")
    assert "--template-file" in deploy_argv
    assert "--subscription" in deploy_argv


async def test_mutations_are_refused_without_digest_bound_consent() -> None:
    spec = _spec()
    executor = FakeExecutor()
    adapter = AzCliClientAdapter(executor=executor)

    stale = DeploymentConsent(
        consent_id="c",
        target_scope_digest="a-different-digest",
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )
    with pytest.raises(MutationNotAuthorized):
        await adapter.execute_plan(spec, stale)

    unauthorized = _consent(spec, authorized=False)
    with pytest.raises(MutationNotAuthorized):
        await adapter.execute_plan(spec, unauthorized)

    with pytest.raises(MutationNotAuthorized):
        await adapter.delete_resource(spec.target_scope, "res-1", stale)

    # No az mutation ever ran.
    assert executor.calls == []


async def test_status_and_consented_delete() -> None:
    scope = _spec().target_scope
    executor = FakeExecutor(
        {
            "resource show": (
                0,
                json.dumps({"properties": {"provisioningState": "Succeeded"}}),
                "",
            ),
            "resource delete": (0, "", ""),
        }
    )
    adapter = AzCliClientAdapter(executor=executor)

    status = await adapter.get_resource_status(scope, "res-1")
    assert status.provisioning_state == "Succeeded"
    assert status.health_state == "Healthy"

    consent = DeploymentConsent(
        consent_id="c",
        target_scope_digest=scope.digest(),
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )
    await adapter.delete_resource(scope, "res-1", consent)
    assert any(argv[1:3] == ("resource", "delete") for argv in executor.calls)


async def test_az_failures_surface_argv_and_stderr() -> None:
    executor = FakeExecutor({"account show": (1, "", "az: not logged in")})
    adapter = AzCliClientAdapter(executor=executor)

    with pytest.raises(AzCliError) as excinfo:
        await adapter.discover_environment(_spec().target_scope)

    assert "not logged in" in str(excinfo.value)


# ── the az executor: its own, with its own declared environment ─────────────
#
# `az` used to run through vibey's GIT executor, which copied the worker's whole
# environment minus GIT_*. It has an executor of its own now, whose environment is
# declared: the system basics plus the Azure CLI's own configuration variables.


def test_the_default_executor_is_the_az_one_not_the_git_one() -> None:
    adapter = AzCliClientAdapter()

    assert isinstance(adapter.executor, AzCliSubprocessExecutor)
    assert isinstance(adapter.executor, AzCliSubprocessExecutorInterface)


def test_the_az_environment_is_declared_and_carries_no_vibey_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in {
        "VIBEY_PG_URL": "postgresql://vibey:secret@db/vibey",
        "PGPASSWORD": "secret",
        "GH_TOKEN": "ghp_secret",
        "AZURE_OPENAI_API_KEY": "model-key",
        "AZURE_CONFIG_DIR": "/home/worker/.azure",
        "AZURE_CORE_OUTPUT": "json",
        "AZURE_DEFAULTS_GROUP": "rg",
    }.items():
        monkeypatch.setenv(name, value)

    env = AzCliSubprocessExecutor().environment.build()

    assert "AZURE_CONFIG_DIR" in AzCli.AZ_CLI_ENV_ALLOW
    assert env["AZURE_CONFIG_DIR"] == "/home/worker/.azure"
    assert env["AZURE_CORE_OUTPUT"] == "json"
    assert env["AZURE_DEFAULTS_GROUP"] == "rg"
    assert "PATH" in env
    for secret in ("VIBEY_PG_URL", "PGPASSWORD", "GH_TOKEN", "AZURE_OPENAI_API_KEY"):
        assert secret not in env


def test_an_operator_can_declare_more_for_az_but_never_vibeys_own() -> None:
    executor = AzCliSubprocessExecutor(env_allow=("AZURE_CLIENT_ID",))
    assert executor.environment.allow_list.admits("AZURE_CLIENT_ID")
    with pytest.raises(ValueError, match="VIBEY_PG_URL"):
        AzCliSubprocessExecutor(env_allow=("VIBEY_PG_URL",))


async def test_the_az_executor_runs_az_only() -> None:
    with pytest.raises(ValueError, match="az only"):
        await AzCliSubprocessExecutor().execute(("git", "status"))


async def test_a_real_az_process_sees_none_of_the_workers_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end: a stand-in `az` on PATH records the names it was started with."""
    log = tmp_path / "az-env.log"
    fake = tmp_path / "bin" / "az"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\nenv | sed "s/=.*//" > "{log}"\necho "{{}}"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{fake.parent}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://vibey:secret@db/vibey")
    monkeypatch.setenv("PGPASSWORD", "secret")

    await AzCliClientAdapter().discover_environment(_spec().target_scope)

    names = set(log.read_text().split())
    assert "PATH" in names
    assert not {n for n in names if n.startswith(("VIBEY_", "PG"))}


def _program(tmp_path: Path, name: str, body: str) -> str:
    """A real executable for a test to run: hermetic, and nothing is patched."""
    path = tmp_path / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return str(path)


async def test_a_cancelled_az_call_terminates_and_reaps_its_process(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    # More than the pipe and the stream buffer hold, so the pid is written only once
    # `execute` is reading. A cancel before that is asyncio's to clean up, not ours.
    body = f"head -c 1048576 /dev/zero; echo $$ > '{pid_file}'; exec sleep 30"
    program = _program(tmp_path, "az", body)
    running = asyncio.create_task(AzCliSubprocessExecutor().execute((program, "account", "show")))
    while not (pid_file.exists() and pid_file.read_text().strip()):
        await asyncio.sleep(0.01)

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    with pytest.raises(ProcessLookupError):  # terminated and reaped
        os.kill(int(pid_file.read_text()), 0)


def _foreign() -> DeploymentSpec:
    spec = _spec()
    return replace(spec, target_scope=replace(spec.target_scope, provider="openstack"))


async def test_every_method_refuses_a_non_azure_scope() -> None:
    foreign = _foreign()
    executor = FakeExecutor()
    adapter = AzCliClientAdapter(executor=executor)
    consent = _consent(foreign)  # a valid consent: only the provider is wrong
    message = re.escape("the az adapter deploys provider 'azure' only; this scope is 'openstack'")

    with pytest.raises(ScopeProviderMismatchError, match=message):
        await adapter.discover_environment(foreign.target_scope)
    with pytest.raises(ScopeProviderMismatchError, match=message):
        await adapter.execute_plan(foreign, consent)
    with pytest.raises(ScopeProviderMismatchError, match=message):
        await adapter.get_resource_status(foreign.target_scope, "res-1")
    with pytest.raises(ScopeProviderMismatchError, match=message):
        await adapter.delete_resource(foreign.target_scope, "res-1", consent)

    assert executor.calls == []


async def test_the_provider_is_checked_before_consent() -> None:
    foreign = _foreign()
    executor = FakeExecutor()
    adapter = AzCliClientAdapter(executor=executor)
    stale = DeploymentConsent(
        consent_id="c",
        target_scope_digest="a-different-digest",
        granted_by="operator",
        granted_at=NOW,
        explicit_mutation_authorized=True,
    )

    with pytest.raises(ScopeProviderMismatchError):
        await adapter.execute_plan(foreign, stale)
    with pytest.raises(ScopeProviderMismatchError):
        await adapter.delete_resource(foreign.target_scope, "res-1", stale)

    assert executor.calls == []


class _OneAnswer:
    """A CommandExecutor that answers every argv with one scripted result, or raises it."""

    def __init__(self, answer: CommandResult | BaseException) -> None:
        self.answer = answer
        self.calls: list[tuple[str, ...]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


def test_az_preflight_is_declared_on_the_adapter() -> None:
    assert AzCliClientAdapter.PROVIDER == "azure"
    assert AzCliClientAdapter.PREFLIGHT_ARGV == ("az", "account", "show", "-o", "none")
    assert AzCliClientAdapter.LOGIN_HINT == "a logged-in Azure CLI: run `az login` first"


@pytest.mark.parametrize(
    ("answer", "ready"),
    [
        (CommandResult(0, "", ""), True),
        (CommandResult(1, "", "Please run 'az login' to setup account."), False),
        (FileNotFoundError(2, "No such file or directory", "az"), False),
    ],
)
async def test_az_preflight_is_ready_only_when_the_account_shows(
    answer: CommandResult | BaseException, ready: bool
) -> None:
    executor = _OneAnswer(answer)

    assert await AzCliClientAdapter(executor=executor).preflight() is ready
    assert executor.calls == [("az", "account", "show", "-o", "none")]


# --- preview_plan (#509) ---

_EXISTS = ("az", "group", "exists")
_WHAT_IF = ("az", "deployment", "group", "what-if")


class _ReadingExecutor(ScriptedCommandExecutor):
    """Reads the template file a what-if names, before the adapter deletes it."""

    def __init__(self, responses: dict[tuple[str, ...], CommandResult]) -> None:
        super().__init__(responses)
        self.templates: list[tuple[Path, dict[str, object]]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        if "--template-file" in argv:
            path = Path(argv[argv.index("--template-file") + 1])
            self.templates.append((path, json.loads(path.read_text())))
        return await super().execute(argv)


def _existing_group(what_if: CommandResult) -> _ReadingExecutor:
    return _ReadingExecutor({_EXISTS: CommandResult(0, "true", ""), _WHAT_IF: what_if})


def test_the_adapter_declares_the_preview_port() -> None:
    assert isinstance(AzCliClientAdapter(), CloudPlanPreviewPortInterface)


async def test_preview_of_a_missing_group_creates_every_rendered_resource() -> None:
    executor = ScriptedCommandExecutor({_EXISTS: CommandResult(0, "false", "")})

    changes = await AzCliClientAdapter(executor=executor).preview_plan(_spec())

    assert [change.action for change in changes] == [ChangeAction.CREATE, ChangeAction.CREATE]
    assert [change.resource_type for change in changes] == ["Microsoft.App", "Microsoft.App"]
    assert changes[0].resource_id.endswith("/Microsoft.App/managedEnvironments/vibey-spec-az-1-env")
    assert changes[1].resource_id.endswith("/Microsoft.App/containerApps/vibey-spec-az-1")
    assert executor.calls == [
        (*_EXISTS, "--name", "rg-vibey-dev", "--subscription", "sub-456", "-o", "json")
    ]


async def test_preview_runs_what_if_on_an_existing_group() -> None:
    prefix = "/subscriptions/s/resourceGroups/rg/providers/Microsoft.App"
    payload = {
        "status": "Succeeded",
        "changes": [
            {"resourceId": f"{prefix}/containerApps/a", "changeType": "Modify"},
            {"resourceId": f"{prefix}/managedEnvironments/e", "changeType": "NoChange"},
            {"resourceId": f"{prefix}/containerApps/old", "changeType": "Delete"},
        ],
    }
    executor = _existing_group(CommandResult(0, json.dumps(payload), ""))

    changes = await AzCliClientAdapter(executor=executor).preview_plan(_spec())

    assert [change.action for change in changes] == [
        ChangeAction.MODIFY,
        ChangeAction.NO_CHANGE,
        ChangeAction.DELETE,
    ]
    what_if = executor.calls[1]
    assert what_if[:4] == _WHAT_IF
    assert "--no-pretty-print" in what_if
    [(path, template)] = executor.templates
    assert template["contentVersion"] == "1.0.0.0"
    assert path.name.startswith("vibey-arm-") and not path.exists()


async def test_preview_tolerates_a_non_object_what_if() -> None:
    executor = _existing_group(CommandResult(0, "[]", ""))

    assert await AzCliClientAdapter(executor=executor).preview_plan(_spec()) == ()


async def test_preview_surfaces_az_failures_and_still_deletes_the_template() -> None:
    executor = _existing_group(CommandResult(1, "", "AuthorizationFailed"))

    with pytest.raises(AzCliError, match="AuthorizationFailed"):
        await AzCliClientAdapter(executor=executor).preview_plan(_spec())

    [(path, _template)] = executor.templates
    assert not path.exists()


@pytest.mark.parametrize(
    ("spec", "error"),
    [
        (
            replace(_spec(), target_scope=replace(_spec().target_scope, provider="openstack")),
            ScopeProviderMismatchError,
        ),
        (_spec(service_type="vm"), UnsupportedTopology),
    ],
)
async def test_preview_refuses_before_any_command(
    spec: DeploymentSpec, error: type[Exception]
) -> None:
    executor = ScriptedCommandExecutor()

    with pytest.raises(error):
        await AzCliClientAdapter(executor=executor).preview_plan(spec)

    assert executor.calls == []
