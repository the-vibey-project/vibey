# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.infrastructure.engine.services.in_cluster_apps_client import InClusterAppsClient
from vibey.infrastructure.engine.services.interfaces.apps_api_interface import AppsApiInterface


@dataclass(frozen=True)
class OperatorComposition:
    """What the kopf handlers compose themselves from, handed to them in kopf's memo."""

    open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = BootstrapSupport.build_app
    apps_client: Callable[[], AppsApiInterface] = field(default_factory=InClusterAppsClient)
