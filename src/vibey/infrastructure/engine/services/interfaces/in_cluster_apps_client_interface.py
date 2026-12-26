# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `InClusterAppsClient` offers: an apps API for the cluster it runs in."""

from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface


@runtime_checkable
class InClusterAppsClientInterface(Protocol):
    def connect(self) -> AppsApiInterface:
        """Load the in-cluster configuration and return the apps API."""
        ...

    def __call__(self) -> AppsApiInterface: ...
