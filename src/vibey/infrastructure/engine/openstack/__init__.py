# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The self-hosted OpenStack cloud adapter (sub-doctrine 8.b, ADR-0042).

OpenStack is the sovereign default cloud. This package renders a DeploymentSpec
into the Heat template its CLI adapter deploys; it runs no subprocess itself.
"""

from vibey.infrastructure.engine.openstack.heat import (
    DEFAULT_IMAGE,
    HeatTemplateRenderer,
    UnsupportedHeatTopology,
)

__all__ = ["DEFAULT_IMAGE", "HeatTemplateRenderer", "UnsupportedHeatTopology"]
