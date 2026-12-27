# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Kubernetes apps API, in memory: the Deployments a surface health check reads."""

from __future__ import annotations

from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface


class ApiNotFound(Exception):
    """Shaped like `kubernetes.client.ApiException` for a Deployment that does not exist."""

    status = 404


class InMemoryAppsApi(AppsApiInterface):
    def __init__(
        self, deployments: Mapping[tuple[str, str], tuple[int | None, int | None]] | None = None
    ) -> None:
        # (namespace, name) -> (available, desired)
        self.deployments = dict(deployments or {})
        self.reads: list[tuple[str, str]] = []
        self._failures: dict[tuple[str, str], BaseException] = {}

    def fail(self, namespace: str, name: str, exc: BaseException) -> None:
        """Every later read of this Deployment raises `exc`."""
        self._failures[(namespace, name)] = exc

    def read_namespaced_deployment_status(self, name: str, namespace: str) -> Any:
        self.reads.append((name, namespace))
        if (namespace, name) in self._failures:
            raise self._failures[(namespace, name)]
        if (namespace, name) not in self.deployments:
            raise ApiNotFound(f"no deployment {namespace}/{name}")
        available, desired = self.deployments[(namespace, name)]
        return SimpleNamespace(
            status=SimpleNamespace(available_replicas=available),
            spec=SimpleNamespace(replicas=desired),
        )
