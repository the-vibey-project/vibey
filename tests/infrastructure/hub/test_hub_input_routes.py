# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's run-input routes (ADR-0108): `POST|GET /api/v1/projects/{id}/inputs`, offered when
the hub is built with inputs, `run` to add and `view` to list, refused in the hub's own words.

Over the real `HubInputsService` and a fake `RunInputsInterface`. Module-level test functions
rather than a class with an interface beside it (ADR-0016)."""

from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI

from vibey.application.engine.dto import HubPrincipal
from vibey.application.engine.hub.hub_inputs_service import HubInputsService
from vibey.application.engine.hub.interfaces.hub_inputs_service_interface import (
    HubInputsServiceInterface,
)
from vibey.domain.engine.errors import (
    InputStoreError,
    InputStoreUnavailable,
    RunInputRefused,
    UnknownProject,
)
from vibey.domain.engine.hub_binding import HUB_BINDING
from vibey.domain.engine.hub_scope import AGENT_DEFAULT_SCOPES, HubForbidden, HubScope
from vibey.domain.engine.run_input import InputKind, InputListing, RunInput
from vibey.infrastructure.engine.hub.app import HubAppFactory
from vibey.infrastructure.engine.hub.authenticator import (
    AgentTokenAuthenticator,
    FirstOf,
    HubRequest,
    LocalTokenAuthenticator,
)

HOST = "127.0.0.1:8765"
AGENT = {"authorization": "Bearer ag3nt", "host": HOST}
VIEWER = {"authorization": "Bearer v1ewer", "host": HOST}
PROJECT = "0f6f4c1e-8d6b-4f0e-9a51-6b1f3f1f9a01"
URL = f"/api/v1/projects/{PROJECT}/inputs"


class Viewer:
    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        if request.headers.get("authorization") != "Bearer v1ewer":
            return None
        return HubPrincipal(name="watcher", scopes=frozenset({HubScope.VIEW}))


class FakeInputs:
    """A `RunInputsInterface` that keeps what it is given, or raises what it is told to."""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.added: list[tuple[UUID, InputKind, str, bytes]] = []

    async def add(self, project_id: UUID, kind: InputKind, name: str, data: bytes) -> RunInput:
        if self.error is not None:
            raise self.error
        self.added.append((project_id, kind, name, data))
        return RunInput(digest="ab" * 32, kind=kind, name=name, size=len(data))

    async def listed(self, project_id: UUID) -> InputListing:
        if self.error is not None:
            raise self.error
        return InputListing(
            items=tuple(RunInput("cd" * 32, k, n, len(d)) for _, k, n, d in self.added), skipped=2
        )

    async def materialize(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the hub route never materializes")


class Quiet:
    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    def subscribe(self, project_id: Any) -> Any:
        raise AssertionError


def _app(*, inputs: HubInputsServiceInterface | None) -> FastAPI:
    async def ready() -> bool:
        return True

    return HubAppFactory().build(
        None,  # type: ignore[arg-type] -- no other route is called here
        authenticator=FirstOf(
            [
                LocalTokenAuthenticator("t0ken"),
                AgentTokenAuthenticator("ag3nt", AGENT_DEFAULT_SCOPES),
                Viewer(),
            ]
        ),
        allowed_hosts=HUB_BINDING.allowed_hosts(8765, frozenset()),
        ready=ready,
        live=Quiet(),  # type: ignore[arg-type]
        inputs=inputs,
    )


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=f"http://{HOST}")


async def test_the_routes_are_absent_from_a_hub_built_without_inputs() -> None:
    app = _app(inputs=None)
    async with _client(app) as client:
        assert (await client.get(URL, headers=AGENT)).status_code == 404
    assert URL.replace(PROJECT, "{project_id}") not in app.openapi()["paths"]


async def test_the_agent_adds_a_paste_and_lists_it_without_its_content() -> None:
    fake = FakeInputs()
    async with _client(_app(inputs=HubInputsService(fake))) as client:
        added = await client.post(
            URL, headers=AGENT, json={"text": "make it pink", "name": "brief"}
        )
        listed = await client.get(URL, headers=AGENT)
    assert added.status_code == 200
    assert added.json() == {"digest": "ab" * 32, "kind": "paste", "name": "brief", "size": 12}
    assert fake.added == [(UUID(PROJECT), "paste", "brief", b"make it pink")]
    assert listed.json() == {
        "project_id": PROJECT,
        "inputs": [{"digest": "cd" * 32, "kind": "paste", "name": "brief", "size": 12}],
        "skipped": 2,
    }
    assert "make it pink" not in listed.text


async def test_a_paste_is_named_paste_when_no_name_is_given() -> None:
    fake = FakeInputs()
    async with _client(_app(inputs=HubInputsService(fake))) as client:
        await client.post(URL, headers=AGENT, json={"text": "x"})
    assert fake.added[0][2] == "paste"


async def test_a_viewer_lists_but_cannot_add() -> None:
    async with _client(_app(inputs=HubInputsService(FakeInputs()))) as client:
        assert (await client.get(URL, headers=VIEWER)).status_code == 200
        assert (await client.post(URL, headers=VIEWER, json={"text": "x"})).status_code == 403


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (UnknownProject("no project"), 404),
        (RunInputRefused("too big"), 422),
        (InputStoreUnavailable("store down"), 503),
        (InputStoreError("cannot write"), 502),
    ],
)
async def test_a_refusal_reads_over_http_in_the_hubs_table(error: Exception, status: int) -> None:
    async with _client(_app(inputs=HubInputsService(FakeInputs(error=error)))) as client:
        assert (await client.post(URL, headers=AGENT, json={"text": "x"})).status_code == status
        assert (await client.get(URL, headers=AGENT)).status_code == status


async def test_a_body_beyond_its_bounds_is_refused() -> None:
    async with _client(_app(inputs=HubInputsService(FakeInputs()))) as client:
        assert (await client.post(URL, headers=AGENT, json={"text": ""})).status_code == 422
        assert (
            await client.post(URL, headers=AGENT, json={"text": "x", "extra": 1})
        ).status_code == 422


async def test_the_service_authorises_before_it_reads_anything() -> None:
    service = HubInputsService(FakeInputs())
    nobody = HubPrincipal(name="nobody", scopes=frozenset())
    with pytest.raises(HubForbidden):
        await service.add(nobody, UUID(PROJECT), "paste", "x")
    with pytest.raises(HubForbidden):
        await service.listed(nobody, UUID(PROJECT))


def test_the_default_service_policy_is_the_hubs() -> None:
    assert isinstance(HubInputsService(FakeInputs()), HubInputsServiceInterface)
