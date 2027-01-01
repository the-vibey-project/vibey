# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[deploy]` names a target that has an adapter, and an IaC format that adapter runs."""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.services.config import Config


def _deploy(toml: str) -> DeployConfig:
    return Config.load_config_from_string('[project]\nname = "x"\n\n' + toml).deploy


def test_default_deploy_config_is_sovereign() -> None:
    assert DeployConfig() == DeployConfig(enabled=False, target="openstack", iac="heat")
    assert _deploy("") == DeployConfig()
    assert _deploy("[deploy]\nenabled = true\n") == DeployConfig(enabled=True)


def test_azure_target_defaults_its_iac_to_bicep() -> None:
    assert _deploy('[deploy]\ntarget = "azure"\n').iac == "bicep"


def test_azure_accepts_arm() -> None:
    assert _deploy('[deploy]\ntarget = "azure"\niac = "arm"\n').iac == "arm"


def test_unknown_target_is_refused() -> None:
    with pytest.raises(ConfigError) as caught:
        _deploy('[deploy]\ntarget = "aws"\n')

    assert caught.value.path == "deploy.target"
    assert caught.value.message == (
        "must be one of azure, openstack (the targets with an adapter), "
        "or 'paid' for 8.b's default paid cloud, got 'aws'"
    )


@pytest.mark.parametrize(("target", "iac"), [("openstack", "bicep"), ("azure", "heat")])
def test_iac_must_match_the_target(target: str, iac: str) -> None:
    with pytest.raises(ConfigError) as caught:
        _deploy(f'[deploy]\ntarget = "{target}"\niac = "{iac}"\n')

    assert caught.value.path == "deploy.iac"
    assert f"target {target!r} runs" in caught.value.message


def test_from_mapping_reads_a_stored_project_config() -> None:
    stored = {"project": {"name": "p"}, "deploy": {"target": "azure"}}

    assert DeployConfig.from_mapping(stored) == DeployConfig(target="azure", iac="bicep")
    assert DeployConfig.from_mapping({}) == DeployConfig()


@pytest.mark.parametrize(
    ("mapping", "path"),
    [
        ({"deploy": "azure"}, "deploy"),
        ({"deploy": {"enabled": "yes"}}, "deploy.enabled"),
        ({"deploy": {"target": 1}}, "deploy.target"),
        ({"deploy": {"iac": 1}}, "deploy.iac"),
    ],
)
def test_a_value_of_the_wrong_type_is_refused(mapping: dict[str, object], path: str) -> None:
    with pytest.raises(ConfigError) as caught:
        DeployConfig.from_mapping(mapping)

    assert caught.value.path == path
    assert "must be a" in caught.value.message


def test_every_target_declares_a_default_region_and_iac() -> None:
    assert set(DeployConfig.REGION_BY_TARGET) == set(DeployConfig.IAC_BY_TARGET)
    assert all(DeployConfig.IAC_BY_TARGET.values())
    assert DeployConfig.REGION_BY_TARGET == {"openstack": "RegionOne", "azure": "eastus"}


def test_skip_is_off_unless_declared() -> None:
    assert _deploy("").skip is False
    assert _deploy("[deploy]\nenabled = true\n").skip is False
    assert _deploy("[deploy]\nskip = true\n") == DeployConfig(skip=True)


def test_skip_must_be_true_or_false() -> None:
    with pytest.raises(ConfigError, match="'skip' must be a bool"):
        _deploy('[deploy]\nskip = "yes"\n')
