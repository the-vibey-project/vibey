# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any

from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.infrastructure.engine.models.heat import Heat
from vibey.infrastructure.engine.models.unsupported_heat_topology import UnsupportedHeatTopology
from vibey.infrastructure.engine.services.interfaces.heat_template_renderer_interface import (
    HeatTemplateRendererInterface,
)


class HeatTemplateRenderer(HeatTemplateRendererInterface):
    def __init__(self, *, image: str = Heat.DEFAULT_IMAGE) -> None:
        self._image = image

    @property
    def image(self) -> str:
        return self._image

    def render(self, spec: DeploymentSpec) -> dict[str, Any]:
        topology = spec.topology
        if topology.iac_provider.lower() != "heat":
            raise UnsupportedHeatTopology(f"iac_provider {topology.iac_provider!r}")
        if topology.service_type != "container_app":
            raise UnsupportedHeatTopology(f"service_type {topology.service_type!r}")
        if topology.instances < 1:
            raise UnsupportedHeatTopology(f"instances {topology.instances}")

        app = "vibey-" + spec.spec_id[:20].lower().replace("_", "-")
        resources: dict[str, Any] = {}
        if topology.ingress_enabled:
            resources["ingress"] = self._ingress(app, 443 if topology.tls_enabled else 80)
        for index in range(topology.instances):
            resources[f"app_{index}"] = self._container(spec, app, index)
        return {
            "heat_template_version": "2018-08-31",
            "description": f"vibey deployment {spec.spec_id}",
            "parameters": {
                "image": {
                    "type": "string",
                    "default": self._image,
                    "description": "Container image to run",
                }
            },
            "resources": resources,
            "outputs": {
                "endpoint": {
                    "description": "Network addresses of the first container",
                    "value": {"get_attr": ["app_0", "addresses"]},
                }
            },
        }

    def _ingress(self, app: str, port: int) -> dict[str, Any]:
        # TLS opens only 443: the image terminates TLS itself, no load balancer is made.
        return {
            "type": "OS::Neutron::SecurityGroup",
            "properties": {
                "name": f"{app}-ingress",
                "rules": [
                    {
                        "direction": "ingress",
                        "protocol": "tcp",
                        "port_range_min": port,
                        "port_range_max": port,
                        "remote_ip_prefix": "0.0.0.0/0",
                    }
                ],
            },
        }

    def _container(self, spec: DeploymentSpec, app: str, index: int) -> dict[str, Any]:
        scope = spec.target_scope
        properties: dict[str, Any] = {
            "name": f"{app}-{index}",
            "image": {"get_param": "image"},
            "restart_policy": "always",
            "labels": {
                **scope.tags,
                "vibey.spec_id": spec.spec_id,
                "vibey.environment": scope.environment,
            },
        }
        if spec.topology.ingress_enabled:
            # OS::Zun::Container has no port property: the security group exposes ingress.
            properties["security_groups"] = [{"get_resource": "ingress"}]
        return {"type": "OS::Zun::Container", "properties": properties}
