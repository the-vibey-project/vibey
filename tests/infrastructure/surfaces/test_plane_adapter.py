# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Plane adapter's idempotency key, on the HTTP fake (ADR-0047 lane S04)."""

from __future__ import annotations

import pytest

from tests.fakes.http import InMemoryHttpServer
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter

ITEMS = "https://plane.test/api/v1/workspaces/ws/projects/p1/work-items/"


def _adapter(server: InMemoryHttpServer, **kwargs: float) -> PlaneTrackerAdapter:
    return PlaneTrackerAdapter(
        url="https://plane.test",
        token="t",
        workspace_slug="ws",
        project_id="p1",
        opener=server,
        **kwargs,
    )


async def test_plane_create_with_a_key_sends_external_source_and_id() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ITEMS, status=201, body={"id": "abc"})

    assert await _adapter(server).create_ticket("t", "d", idempotency_key="k-1") == "abc"

    assert server.json(0) == {
        "name": "t",
        "description": "d",
        "external_source": "vibey",
        "external_id": "k-1",
    }


async def test_plane_create_without_a_key_sends_neither() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ITEMS, status=201, body={"id": "abc"})

    await _adapter(server).create_ticket("t", "d")

    assert server.json(0) == {"name": "t", "description": "d"}


async def test_plane_duplicate_key_returns_the_first_ticket() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ITEMS, status=409, body={"error": "duplicate", "id": "abc"})

    assert await _adapter(server).create_ticket("t", "d", idempotency_key="k-1") == "abc"


@pytest.mark.parametrize(
    ("body", "key"),
    [
        ({"error": "duplicate"}, "k-1"),
        (b"not json", "k-1"),
        (b"[1]", "k-1"),
        ({"id": "abc"}, None),
    ],
)
async def test_plane_409_that_names_no_ticket_of_ours_is_a_runtime_error(
    body: bytes | dict[str, object], key: str | None
) -> None:
    server = InMemoryHttpServer()
    server.route("POST", ITEMS, status=409, body=body)

    with pytest.raises(RuntimeError, match="Plane API error 409"):
        await _adapter(server).create_ticket("t", "d", idempotency_key=key)


@pytest.mark.parametrize("timeout", [0.0, -1.0])
def test_plane_refuses_a_non_positive_timeout(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout must be positive"):
        _adapter(InMemoryHttpServer(), timeout=timeout)


async def test_in_memory_tracker_same_key_returns_the_same_ticket() -> None:
    tracker = InMemoryTracker()

    first = await tracker.create_ticket("t", "d", idempotency_key="a")
    again = await tracker.create_ticket("t", "d", idempotency_key="a")
    other = await tracker.create_ticket("t", "d", idempotency_key="b")
    keyless = await tracker.create_ticket("t", "d")

    assert first == again
    assert len({first, other, keyless}) == len(tracker.tickets) == 3
