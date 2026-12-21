# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.services.interfaces.cloud_client_port_interface import (
    CloudClientPortInterface,
)


class Azure:
    """The Azure control-plane seam used by the deployment stage set."""

    AzureClientPort = CloudClientPortInterface
