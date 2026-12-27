# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[deploy] target = "paid"` reaches 8.b's default paid cloud and remembers the word (#518)."""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.paid_surface import PaidSurface
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.paid_default import PaidDefault
from vibey.domain.engine.services.paid_defaults import PaidDefaults


def _paid() -> DeployConfig:
    return DeployConfig.from_mapping({"deploy": {"target": "paid"}})


def test_paid_declares_the_default_paid_cloud_and_remembers_the_word() -> None:
    deploy = Config.load_config_from_string(
        '[project]\nname = "x"\n[deploy]\ntarget = "paid"\n'
    ).deploy

    assert (deploy.target, deploy.declared_target, deploy.iac) == ("azure", "paid", "bicep")
    assert deploy.enabled is False


@pytest.mark.parametrize("target", ["openstack", "azure"])
def test_a_named_target_is_not_a_declaration(target: str) -> None:
    deploy = DeployConfig.from_mapping({"deploy": {"target": target}})

    assert (deploy.target, deploy.declared_target) == (target, "")
    assert deploy.declaration_note == ""


def test_the_default_stays_sovereign() -> None:
    deploy = DeployConfig.from_mapping({})

    assert (deploy.target, deploy.declared_target, deploy.declaration_note) == ("openstack", "", "")


def test_paid_takes_only_an_iac_its_default_cloud_runs() -> None:
    with pytest.raises(ConfigError) as caught:
        DeployConfig.from_mapping({"deploy": {"target": "paid", "iac": "heat"}})

    assert caught.value.path == "deploy.iac"


def test_the_declaration_is_outside_equality() -> None:
    assert _paid() == DeployConfig.from_mapping({"deploy": {"target": "azure"}})


def test_the_note_names_the_declaration() -> None:
    assert _paid().declaration_note == (
        "azure (declared 'paid': Azure is the default paid cloud until the AWS adapter exists, "
        "sub-doctrine 8.b)"
    )


@pytest.mark.parametrize("target", ["Paid", " paid"])
def test_only_the_exact_word_declares(target: str) -> None:
    with pytest.raises(ConfigError) as caught:
        DeployConfig.from_mapping({"deploy": {"target": target}})

    assert caught.value.path == "deploy.target"


def test_the_paid_catalogue_is_replaceable() -> None:
    catalogue = PaidDefaults(
        tuple(
            PaidDefault(PaidSurface.CLOUD, "Sovereign", "openstack", "the test cloud")
            if default.surface is PaidSurface.CLOUD
            else default
            for default in PaidDefaults.DEFAULT_PAID_DEFAULTS
        ),
        declaration="hosted",
    )

    deploy = DeployConfig.from_mapping({"deploy": {"target": "hosted"}}, catalogue)

    assert (deploy.target, deploy.declared_target) == ("openstack", "hosted")
    assert deploy.declaration_note == (
        "openstack (declared 'hosted': Sovereign is the test cloud, sub-doctrine 8.b)"
    )
