# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Surface health handlers with a fake apps client (no cluster, no database).

Unlike the project handlers, surface health observes Deployments, not
Postgres, so every path here runs without integration.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import kopf
import pytest

from tests.fakes.k8s import InMemoryAppsApi
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.infrastructure.engine.contracts.operator_composition import OperatorComposition
from vibey.infrastructure.engine.controllers.handlers import Handlers
from vibey.infrastructure.engine.services.in_cluster_apps_client import InClusterAppsClient


def _api(
    *, available: int | None, desired: int | None, error: BaseException | None = None
) -> InMemoryAppsApi:
    api = InMemoryAppsApi({("vibey", "plane-api"): (available, desired)})
    if error is not None:
        api.fail("vibey", "plane-api", error)
    return api


async def test_deployment_health_reports_observed_replicas() -> None:
    component = await Handlers.deployment_health(
        "vibey", "plane-api", client_factory=lambda: _api(available=2, desired=2)
    )
    assert (component.deployment, component.available, component.desired) == (
        "plane-api",
        2,
        2,
    )


async def test_deployment_health_treats_missing_counts_as_zero() -> None:
    component = await Handlers.deployment_health(
        "vibey", "plane-api", client_factory=lambda: _api(available=None, desired=None)
    )
    assert (component.available, component.desired) == (0, None)


async def test_deployment_health_treats_read_failure_as_down() -> None:
    component = await Handlers.deployment_health(
        "vibey",
        "plane-api",
        client_factory=lambda: _api(available=0, desired=0, error=RuntimeError("gone")),
    )
    assert (component.available, component.desired) == (0, None)


def test_surface_deployments_rejects_malformed_specs() -> None:
    assert Handlers._surface_deployments({"components": [{"deployment": "a"}]}) == ["a"]
    assert Handlers._surface_deployments({}) == []
    with pytest.raises(ValueError, match="must be a list"):
        Handlers._surface_deployments({"components": "nope"})
    with pytest.raises(ValueError, match="must name a deployment"):
        Handlers._surface_deployments({"components": [{"name": "a"}]})
    with pytest.raises(ValueError, match="must name a deployment"):
        Handlers._surface_deployments({"components": ["a"]})


async def test_reconcile_surface_reports_ready_and_degraded() -> None:
    api = InMemoryAppsApi({("vibey", "plane-api"): (1, 1)})
    status = await Handlers.reconcile_surface(
        name="tracker",
        namespace="vibey",
        spec={"components": [{"deployment": "plane-api"}, {"deployment": "plane-web"}]},
        client_factory=lambda: api,
    )
    assert status["surface"] == "tracker"
    assert status["conditions"] == [
        {
            "type": "Ready",
            "status": "False",
            "reason": "Degraded",
            "message": "no serving pods for: plane-web",
        }
    ]
    assert api.reads == [("plane-api", "vibey"), ("plane-web", "vibey")]


def test_the_in_cluster_client_loads_its_config_then_builds_the_api() -> None:
    order: list[str] = []
    api = InMemoryAppsApi()

    def build() -> InMemoryAppsApi:
        order.append("api")
        return api

    client = InClusterAppsClient(load_config=lambda: order.append("config"), api=build)
    assert client() is api
    assert order == ["config", "api"]


def test_handlers_default_to_the_production_composition() -> None:
    composition = Handlers._composition(None)
    assert composition is Handlers.DEFAULT_COMPOSITION
    assert Handlers._composition(kopf.Memo()) is composition
    assert composition.open_app is BootstrapSupport.build_app
    assert isinstance(composition.apps_client, InClusterAppsClient)


@pytest.mark.parametrize("handler", [Handlers.on_surface_create, Handlers.reconcile_surface_cron])
async def test_memo_composition_reaches_reconcile_surface(handler: Any) -> None:
    api = InMemoryAppsApi({("vibey", "plane-api"): (1, 1)})
    patch_obj = kopf.Patch()
    await handler(
        spec={"components": [{"deployment": "plane-api"}]},
        name="tracker",
        namespace="vibey",
        patch=patch_obj,
        memo=kopf.Memo(
            composition=OperatorComposition(
                open_app=BootstrapSupport.build_app, apps_client=lambda: api
            )
        ),
    )
    assert patch_obj.status["surface"] == "tracker"
    assert api.reads == [("plane-api", "vibey")]


class _Opened(Exception):
    pass


@asynccontextmanager
async def _open_app() -> AsyncIterator[Any]:
    raise _Opened
    yield  # pragma: no cover


@pytest.mark.parametrize("handler", [Handlers.on_create, Handlers.reconcile])
async def test_memo_composition_opens_the_application(handler: Any) -> None:
    memo = kopf.Memo(composition=OperatorComposition(open_app=_open_app))
    with pytest.raises(_Opened):
        await handler(spec={}, status={}, name="demo", patch=kopf.Patch(), memo=memo)


def test_run_seeds_the_memo_with_the_default_composition() -> None:
    calls: list[dict[str, Any]] = []
    Handlers.run(namespace="vibey", runner=lambda **kwargs: calls.append(kwargs))
    (call,) = calls
    assert (call["namespace"], call["clusterwide"]) == ("vibey", False)
    assert call["memo"].composition is Handlers.DEFAULT_COMPOSITION
