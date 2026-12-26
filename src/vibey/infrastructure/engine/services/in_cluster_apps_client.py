# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Callable

from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface
from vibey.infrastructure.engine.services.interfaces.in_cluster_apps_client_interface import (
    InClusterAppsClientInterface,
)


class InClusterAppsClient(InClusterAppsClientInterface):
    """The apps client. In-cluster only: the operator never runs anywhere else, so there is
    no kubeconfig fallback to cover."""

    def __init__(
        self,
        *,
        load_config: Callable[[], None] | None = None,
        api: Callable[[], AppsApiInterface] | None = None,
    ) -> None:
        self._load_config = load_config
        self._api = api

    def connect(self) -> AppsApiInterface:
        # Imported here: the Kubernetes client is only needed where the operator runs.
        from kubernetes import client, config  # type: ignore[import-untyped]

        load_config = self._load_config or config.load_incluster_config
        api = self._api or client.AppsV1Api
        load_config()
        return api()

    def __call__(self) -> AppsApiInterface:
        return self.connect()
