# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""HeatTemplateRenderer: a pure DeploymentSpec -> HOT template mapping. No service needed."""

import dataclasses
from typing import Any

import pytest

from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.models.heat import Heat
from vibey.infrastructure.engine.models.unsupported_heat_topology import UnsupportedHeatTopology
from vibey.infrastructure.engine.services.heat_template_renderer import HeatTemplateRenderer
from vibey.infrastructure.engine.services.interfaces.heat_template_renderer_interface import (
    HeatTemplateRendererInterface,
)


def _spec(**topology_changes: Any) -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="spec-os-1",
        version="1.0.0",
        target_scope=AzureTargetScope(
            tenant_id="proj-1",
            subscription_id="cloud-1",
            resource_group="rg-vibey-dev",
            environment="dev",
            region="RegionOne",
            provider="openstack",
            tags={"owner": "vibey"},
        ),
        identity=IdentityAuthority(
            identity_type="workload_identity_oidc",
            principal_id="principal-789",
            approved_roles=("Contributor",),
        ),
        topology=dataclasses.replace(
            TopologyConfig("container_app", "heat", "m1.small", instances=2),
            **topology_changes,
        ),
        recovery_policy=RecoveryPolicy(
            progressive_exposure="revision",
            auto_rollback_on_health_failure=True,
            max_rollback_attempts=2,
        ),
        verification=VerificationContract(
            health_endpoint="/health", smoke_tests=(), bake_window_seconds=60
        ),
        cost_boundary=CostBoundary(max_monthly_budget_usd=100.0, max_deployment_cost_usd=10.0),
    )


def _container(index: int) -> dict[str, Any]:
    return {
        "type": "OS::Zun::Container",
        "properties": {
            "name": f"vibey-spec-os-1-{index}",
            "image": {"get_param": "image"},
            "restart_policy": "always",
            "labels": {
                "owner": "vibey",
                "vibey.spec_id": "spec-os-1",
                "vibey.environment": "dev",
            },
            "security_groups": [{"get_resource": "ingress"}],
        },
    }


def _sample() -> dict[str, Any]:
    return {
        "heat_template_version": "2018-08-31",
        "description": "vibey deployment spec-os-1",
        "parameters": {
            "image": {
                "type": "string",
                "default": "docker.io/library/nginx:stable",
                "description": "Container image to run",
            }
        },
        "resources": {
            "ingress": {
                "type": "OS::Neutron::SecurityGroup",
                "properties": {
                    "name": "vibey-spec-os-1-ingress",
                    "rules": [
                        {
                            "direction": "ingress",
                            "protocol": "tcp",
                            "port_range_min": 443,
                            "port_range_max": 443,
                            "remote_ip_prefix": "0.0.0.0/0",
                        }
                    ],
                },
            },
            "app_0": _container(0),
            "app_1": _container(1),
        },
        "outputs": {
            "endpoint": {
                "description": "Network addresses of the first container",
                "value": {"get_attr": ["app_0", "addresses"]},
            }
        },
    }


def test_render_matches_the_sample_template():
    assert HeatTemplateRenderer().render(_spec()) == _sample()


def test_plain_ingress_opens_port_80():
    rules = HeatTemplateRenderer().render(_spec(tls_enabled=False))["resources"]["ingress"][
        "properties"
    ]["rules"]
    assert len(rules) == 1
    assert rules[0]["port_range_min"] == rules[0]["port_range_max"] == 80


def test_no_ingress_means_no_security_group():
    resources = HeatTemplateRenderer().render(_spec(ingress_enabled=False))["resources"]
    assert "ingress" not in resources
    apps = [value for key, value in resources.items() if key.startswith("app_")]
    assert len(apps) == 2
    assert all("security_groups" not in app["properties"] for app in apps)


def test_custom_image_is_the_parameter_default():
    renderer = HeatTemplateRenderer(image="registry.local/app:1")
    template = renderer.render(_spec())
    assert template["parameters"]["image"]["default"] == "registry.local/app:1"
    assert renderer.image == "registry.local/app:1"
    assert HeatTemplateRenderer().image == Heat.DEFAULT_IMAGE == "docker.io/library/nginx:stable"


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"iac_provider": "bicep"}, "iac_provider 'bicep'"),
        ({"service_type": "kubernetes_fleet"}, "service_type 'kubernetes_fleet'"),
        ({"instances": 0}, "instances 0"),
    ],
)
def test_render_refuses_what_it_cannot_run(changes, reason):
    with pytest.raises(UnsupportedHeatTopology) as raised:
        HeatTemplateRenderer().render(_spec(**changes))
    assert reason in str(raised.value)
    assert str(raised.value).endswith(
        "the Heat renderer runs iac_provider 'heat', service_type 'container_app' "
        "and at least one instance"
    )
    assert issubclass(UnsupportedHeatTopology, ValueError)


def test_iac_provider_is_matched_without_case():
    assert "resources" in HeatTemplateRenderer().render(_spec(iac_provider="HEAT"))


def test_render_is_deterministic():
    renderer = HeatTemplateRenderer()
    first = renderer.render(_spec())
    second = renderer.render(_spec())
    assert first == second
    first["resources"]["app_0"]["properties"]["labels"]["owner"] = "changed"
    assert second["resources"]["app_0"]["properties"]["labels"]["owner"] == "vibey"
    assert renderer.render(_spec()) == _sample()


def test_renderer_satisfies_its_interface():
    assert isinstance(HeatTemplateRenderer(), HeatTemplateRendererInterface)
