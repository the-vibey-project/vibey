# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one Kubernetes apps call the operator's surface health check makes."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AppsApiInterface(Protocol):
    def read_namespaced_deployment_status(self, name: str, namespace: str) -> Any:
        """The Deployment's observed status and declared replicas."""
        ...
