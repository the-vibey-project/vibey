# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared `[deploy].target` picks the cloud CLI adapter (#888, ADR-0042)."""

import pytest

from tests.fakes.cloud_cli import ScriptedCloudCli
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.unknown_cloud_target import UnknownCloudTarget
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.az_cli_client_adapter import AzCliClientAdapter
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
    CloudClientSelectorInterface,
)
from vibey.infrastructure.engine.services.open_stack_cli_adapter import OpenStackCliAdapter

_OK = CommandResult(0, "", "")
_TARGETS = [("openstack", OpenStackCliAdapter), ("azure", AzCliClientAdapter)]


def test_every_deploy_target_has_a_cli_adapter() -> None:
    assert set(CloudClientSelector.ADAPTERS) == set(DeployConfig.IAC_BY_TARGET)
    assert CloudClientSelector().targets() == ("azure", "openstack")


@pytest.mark.parametrize(("target", "adapter"), _TARGETS)
async def test_select_returns_the_adapter_when_its_cli_is_ready(target: str, adapter: type) -> None:
    cli = ScriptedCloudCli({"openstack": _OK, "az": _OK})

    client = await CloudClientSelector(executor=cli).select(target)

    assert isinstance(client, adapter)
    assert cli.calls == [adapter.PREFLIGHT_ARGV]  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "answer",
    [CommandResult(1, "", "Missing value auth-url"), FileNotFoundError(2, "No such file", "az")],
    ids=["not-logged-in", "not-installed"],
)
async def test_select_refuses_a_cli_that_is_not_ready(
    answer: CommandResult | BaseException,
) -> None:
    cli = ScriptedCloudCli({"az": answer})

    assert await CloudClientSelector(executor=cli).select("azure") is None


@pytest.mark.parametrize(("target", "adapter"), _TARGETS)
def test_login_hint_is_the_adapters_own(target: str, adapter: type) -> None:
    assert CloudClientSelector().login_hint(target) == adapter.LOGIN_HINT  # type: ignore[attr-defined]


async def test_an_unknown_target_is_refused_before_any_command() -> None:
    cli = ScriptedCloudCli()
    selector = CloudClientSelector(executor=cli)
    refusal = r"no cloud CLI adapter for \[deploy\]\.target 'aws'; known: azure, openstack"

    with pytest.raises(UnknownCloudTarget, match=refusal):
        await selector.select("aws")
    with pytest.raises(UnknownCloudTarget, match=refusal):
        selector.login_hint("aws")
    assert cli.calls == []


async def test_the_adapter_map_is_configurable() -> None:
    selector = CloudClientSelector(adapters={"openstack": OpenStackCliAdapter})

    assert selector.targets() == ("openstack",)
    with pytest.raises(UnknownCloudTarget):
        await selector.select("azure")


def test_the_selector_satisfies_its_interface() -> None:
    assert isinstance(CloudClientSelector(), CloudClientSelectorInterface)
