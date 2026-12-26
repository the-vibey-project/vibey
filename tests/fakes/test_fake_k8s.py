# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory apps API answers what the surface health check reads."""

import pytest

from tests.fakes.k8s import InMemoryAppsApi


def test_apps_api_reports_replicas() -> None:
    api = InMemoryAppsApi({("vibey", "plane-api"): (1, 2)})
    reply = api.read_namespaced_deployment_status("plane-api", "vibey")
    assert (reply.status.available_replicas, reply.spec.replicas) == (1, 2)
    assert api.reads == [("plane-api", "vibey")]


def test_apps_api_unknown_deployment_is_a_404() -> None:
    api = InMemoryAppsApi()
    with pytest.raises(Exception) as caught:
        api.read_namespaced_deployment_status("plane-api", "vibey")
    assert getattr(caught.value, "status", None) == 404


def test_apps_api_scripted_failure() -> None:
    api = InMemoryAppsApi({("vibey", "plane-api"): (1, 1)})
    api.fail("vibey", "plane-api", RuntimeError("gone"))
    with pytest.raises(RuntimeError, match="gone"):
        api.read_namespaced_deployment_status("plane-api", "vibey")
