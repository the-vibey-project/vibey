# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class Heat:
    """Renders a DeploymentSpec into a Heat (HOT) template.

    The self-hosted OpenStack counterpart of `vibey.infrastructure.engine.services.unsupported_topology`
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

    DEFAULT_IMAGE = "docker.io/library/nginx:stable"

    _SUPPORTED_NOTE = (
        "the Heat renderer runs iac_provider 'heat', service_type 'container_app' "
        "and at least one instance"
    )
