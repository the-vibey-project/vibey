# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The record-keeping ports, served by their surface lanes (draft ADR-0047 §2)."""

from __future__ import annotations

import pytest

from tests.fakes.surface_lanes import RecordingSurfaceLaneClient
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_operation_parked import SurfaceOperationParked
from vibey.infrastructure.engine.services.queued_config_store import QueuedConfigStore
from vibey.infrastructure.engine.services.queued_docs import QueuedDocs
from vibey.infrastructure.engine.services.queued_tracker import QueuedTracker

TRACKER, DOCS, CONFIG = SurfaceName.TRACKER, SurfaceName.DOCS, SurfaceName.CONFIGURATION

CALLS = [
    (
        QueuedTracker,
        "create_ticket",
        ("t", "d"),
        TRACKER,
        {"title": "t", "description": "d"},
        "T-1",
    ),
    (QueuedTracker, "get_ticket_status", ("T-1",), TRACKER, {"ticket_id": "T-1"}, "open"),
    (QueuedDocs, "create_page", ("t", "c"), DOCS, {"title": "t", "content": "c"}, "P-1"),
    (QueuedDocs, "update_page", ("P-1", "c"), DOCS, {"page_id": "P-1", "content": "c"}, None),
    (QueuedConfigStore, "create_config", ("k", "v"), CONFIG, {"key": "k", "value": "v"}, None),
    (QueuedConfigStore, "get_config", ("k",), CONFIG, {"key": "k"}, "v"),
]


@pytest.mark.parametrize(("port", "method", "given", "surface", "arguments", "answer"), CALLS)
async def test_each_method_is_one_lane_call(
    port: type,
    method: str,
    given: tuple[str, ...],
    surface: SurfaceName,
    arguments: dict[str, str],
    answer: str | None,
) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(surface, method)] = [answer]

    result = await getattr(port(client), method)(*given)

    assert result == answer
    assert client.calls == [(surface, method, arguments, None)]


async def test_the_idempotency_key_is_passed_through() -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(TRACKER, "create_ticket")] = ["T-1"]
    client.script[(DOCS, "create_page")] = ["P-1"]

    await QueuedTracker(client).create_ticket("t", "d", idempotency_key="one")
    await QueuedDocs(client).create_page("t", "c", idempotency_key="two")

    assert [key for *_, key in client.calls] == ["one", "two"]


@pytest.mark.parametrize(
    ("port", "method", "given", "surface", "answer"),
    [
        (port, method, given, surface, answer)
        for port, method, given, surface, _, answer in CALLS
        if answer is not None
    ],
)
async def test_a_wrongly_typed_answer_is_an_error(
    port: type, method: str, given: tuple[str, ...], surface: SurfaceName, answer: str
) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(surface, method)] = [42]

    with pytest.raises(RuntimeError) as refused:
        await getattr(port(client), method)(*given)

    assert str(refused.value) == f"{surface.value}.{method} answered int, not str"


@pytest.mark.parametrize(
    "error", [KeyError("T-9"), SurfaceOperationParked("tracker", "create_ticket", "r-1")]
)
async def test_lane_errors_propagate_unchanged(error: Exception) -> None:
    client = RecordingSurfaceLaneClient()
    client.script[(TRACKER, "get_ticket_status")] = [error]

    with pytest.raises(type(error)) as raised:
        await QueuedTracker(client).get_ticket_status("T-9")

    assert raised.value is error


def test_queued_records_satisfy_their_ports() -> None:
    client = RecordingSurfaceLaneClient()
    tracker: IssueTrackerPortInterface = QueuedTracker(client)
    docs: DocsPortInterface = QueuedDocs(client)
    config: ConfigStorePortInterface = QueuedConfigStore(client)

    assert isinstance(tracker, IssueTrackerPortInterface)
    assert isinstance(docs, DocsPortInterface)
    assert isinstance(config, ConfigStorePortInterface)
