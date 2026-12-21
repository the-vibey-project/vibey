# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Renders a DeploymentSpec into a Heat (HOT) template.

The self-hosted OpenStack counterpart of `vibey.infrastructure.engine.azure.arm`
(sub-doctrine 8.b): a template the OpenStack adapter can hand to
`openstack stack create|update --template FILE`. It covers the deploy
interview's default topology (service_type "container_app") with an optional
ingress security group plus one Zun container per instance. The container
image is a parameter with a public default because the DeploymentSpec
deliberately carries no image -- what to run comes from the project, what to
run it ON comes from the spec.

Unsupported shapes raise instead of guessing: an autonomous deploy must never
improvise infrastructure shape. Rendering is pure -- no file, subprocess or
network.
"""

from typing import Any

from vibey.domain.engine.deployment import DeploymentSpec

DEFAULT_IMAGE = "docker.io/library/nginx:stable"

_SUPPORTED_NOTE = (
    "the Heat renderer runs iac_provider 'heat', service_type 'container_app' "
    "and at least one instance"
)


class UnsupportedHeatTopology(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"{reason}: {_SUPPORTED_NOTE}")


class HeatTemplateRenderer:
    def __init__(self, *, image: str = DEFAULT_IMAGE) -> None:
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
