# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Port contracts for the sovereign surfaces: every implementation of a port honours it alike.

`send_email` and `send_sms` take an idempotency key naming one logical message. No backend can
deduplicate it, so each implementation accepts it and still sends; the surface lane guards it
(ADR-0047 §8). The implementations run without a service: the SMTP relay and the HTTP opener
are the adapters' declared seams.

`create_ticket` takes a key too, and there a repeat creates nothing: the tracker keeps the key.
`create_page` accepts one and promises no more than a create: BookStack has no key to keep.
`send_message` delivers a key once: Matrix deduplicates the transaction id it becomes.
`send_event` keeps one document per key: it becomes the Wazuh document id, so a repeat overwrites.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import cast
from uuid import uuid4

import pytest

from tests.contracts.conftest import RealSurface, surface_backends
from tests.fakes.http import InMemoryHttpServer
from tests.fakes.recording_opener import RecordingOpener
from tests.fakes.smtp import InMemorySmtpServer
from tests.fakes.surface_lanes import InProcessSurfaceLane
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import (
    SecretsPortInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.repositories.in_memory_cache import InMemoryCache
from vibey.infrastructure.engine.repositories.in_memory_config_store import InMemoryConfigStore
from vibey.infrastructure.engine.services.book_stack_docs_adapter import BookStackDocsAdapter
from vibey.infrastructure.engine.services.forward_email_adapter import ForwardEmailAdapter
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_files import InMemoryFiles
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.jira_tracker_adapter import JiraTrackerAdapter
from vibey.infrastructure.engine.services.kannel_sms_adapter import KannelSmsAdapter
from vibey.infrastructure.engine.services.matrix_messaging_adapter import MatrixMessagingAdapter
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter
from vibey.infrastructure.engine.services.queued_email import QueuedEmail
from vibey.infrastructure.engine.services.queued_messaging import QueuedMessaging
from vibey.infrastructure.engine.services.queued_sms import QueuedSms
from vibey.infrastructure.engine.services.wazuh_siem_adapter import WazuhSiemAdapter


def _in_memory_email() -> tuple[EmailPortInterface, Callable[[], int]]:
    email = InMemoryEmail()
    return email, lambda: len(email.sent)


def _smtp_email() -> tuple[EmailPortInterface, Callable[[], int]]:
    server = InMemorySmtpServer()
    adapter = ForwardEmailAdapter(smtp_host="smtp", smtp_port=587, connector=server)
    return adapter, lambda: len(server.messages)


def _in_memory_sms() -> tuple[SmsPortInterface, Callable[[], int]]:
    sms = InMemorySms()
    return sms, lambda: len(sms.sent_sms)


def _kannel_sms() -> tuple[SmsPortInterface, Callable[[], int]]:
    opener = RecordingOpener(b"0: Accepted", b"0: Accepted")
    adapter = KannelSmsAdapter(url="http://sms.local", username="u", password="p", opener=opener)
    return adapter, lambda: len(opener.timeouts)


def _plane_tracker() -> IssueTrackerPortInterface:
    """Plane answers a repeated external id with 409 and the first item's id."""
    server = InMemoryHttpServer()
    url = "https://plane.test/api/v1/workspaces/ws/projects/p1/work-items/"
    server.route("POST", url, status=201, body={"id": "iss-1"})
    server.route("POST", url, status=409, body={"id": "iss-1"})
    server.route("GET", f"{url}iss-1/", body={"state": {"name": "Todo"}})
    server.route("GET", f"{url}missing/", status=404)
    return PlaneTrackerAdapter(
        url="https://plane.test", token="t", workspace_slug="ws", project_id="p1", opener=server
    )


def _jira_tracker() -> IssueTrackerPortInterface:
    """Jira has no key of its own: the adapter searches its label before it creates."""
    server = InMemoryHttpServer()
    base = "https://jira.test/rest/api/2"
    server.route("POST", f"{base}/issue", status=201, body={"key": "VIB-1"})
    server.route(
        "GET", f"{base}/issue/VIB-1?fields=status", body={"fields": {"status": {"name": "To Do"}}}
    )
    server.route("GET", f"{base}/issue/missing?fields=status", status=404)
    # The first search finds nothing, every later one finds the issue that was then created.
    server.route_prefix("GET", f"{base}/search", body={"issues": []})
    server.route_prefix("GET", f"{base}/search", body={"issues": [{"key": "VIB-1"}]})
    return JiraTrackerAdapter(
        base_url="https://jira.test",
        project_key="VIB",
        token="t",
        auth_scheme="bearer",
        opener=server,
    )


_TRACKER: dict[str, Callable[[], IssueTrackerPortInterface]] = {
    "in-memory": InMemoryTracker,
    "jira": _jira_tracker,
    "plane": _plane_tracker,
}


def _in_memory_docs() -> tuple[DocsPortInterface, Callable[[str], str]]:
    docs = InMemoryDocs()
    return docs, lambda page_id: docs.pages[page_id]["content"]


def _bookstack_docs() -> tuple[DocsPortInterface, Callable[[str], str]]:
    server = InMemoryHttpServer()
    server.route("POST", "https://docs.test/api/pages", body={"id": 7})
    server.route("PUT", "https://docs.test/api/pages/7", body={"id": 7})
    adapter = BookStackDocsAdapter(
        url="https://docs.test", token_id="i", token_secret="s", opener=server
    )
    return adapter, lambda page_id: str(server.json(-1)["html"])  # type: ignore[index]


_DOCS: dict[str, Callable[[], tuple[DocsPortInterface, Callable[[str], str]]]] = {
    "in-memory": _in_memory_docs,
    "bookstack": _bookstack_docs,
}


def _in_memory_messaging() -> tuple[MessagingPortInterface, Callable[[], int]]:
    messaging = InMemoryMessaging()
    return messaging, lambda: len(messaging.sent)


def _matrix_messaging() -> tuple[MessagingPortInterface, Callable[[], int]]:
    """The homeserver keeps one event per transaction id, which is the last path segment."""
    server = InMemoryHttpServer()
    server.route_prefix("PUT", "https://matrix.test/", body={"event_id": "$e"})
    adapter = MatrixMessagingAdapter(url="https://matrix.test", token="t", opener=server)
    return adapter, lambda: len({seen.url for seen in server.requests})


_MESSAGING: dict[str, Callable[[], tuple[MessagingPortInterface, Callable[[], int]]]] = {
    "in-memory": _in_memory_messaging,
    "matrix": _matrix_messaging,
}


def _in_memory_siem() -> tuple[SiemPortInterface, Callable[[], int]]:
    siem = InMemorySiem()
    return siem, lambda: len(siem.documents)


def _wazuh_siem() -> tuple[SiemPortInterface, Callable[[], int]]:
    """The indexer keeps one document per id, which is the URL a keyed event is PUT to."""
    server = InMemoryHttpServer()
    server.route_prefix("PUT", "https://wazuh.test/", body={"result": "created"})
    adapter = WazuhSiemAdapter(url="https://wazuh.test", opener=server)
    return adapter, lambda: len({seen.url for seen in server.requests})


_SIEM: dict[str, Callable[[], tuple[SiemPortInterface, Callable[[], int]]]] = {
    "in-memory": _in_memory_siem,
    "wazuh": _wazuh_siem,
}


async def _tracker(name: str, open_lane: OpenLane) -> IssueTrackerPortInterface:
    if name == _LANE:
        lane = await open_lane(SurfaceName.TRACKER, InMemoryTracker())
        return cast(IssueTrackerPortInterface, lane.port)
    return _TRACKER[name]()


async def _nothing_to_wait_for() -> None:
    """A direct adapter's effect has landed when its call returns."""


_EMAIL: dict[str, Callable[[], tuple[EmailPortInterface, Callable[[], int]]]] = {
    "in-memory": _in_memory_email,
    "smtp": _smtp_email,
}
_SMS: dict[str, Callable[[], tuple[SmsPortInterface, Callable[[], int]]]] = {
    "in-memory": _in_memory_sms,
    "kannel": _kannel_sms,
}


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_EMAIL))
async def test_email_send_accepts_an_idempotency_key(name: str) -> None:
    port, sent = _EMAIL[name]()
    await port.send_email("ops@example.org", "s", "b", idempotency_key="k")
    await port.send_email("ops@example.org", "s", "b", idempotency_key="k")
    assert sent() == 2  # accepted, not deduplicated: the guard owns that


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_SMS))
async def test_sms_send_accepts_an_idempotency_key(name: str) -> None:
    port, sent = _SMS[name]()
    await port.send_sms("+15550100", "hello", idempotency_key="k")
    await port.send_sms("+15550100", "hello", idempotency_key="k")
    assert sent() == 2  # accepted, not deduplicated: the guard owns that


# The keyed contracts also run through a lane. Email and SMS do not: a lane deduplicates their
# key on purpose (ADR-0047 section 8), so "accepted twice" is an adapter's contract only.
_LANE = "lane"
OpenLane = Callable[[SurfaceName, object], Awaitable[InProcessSurfaceLane]]


@pytest.fixture
async def open_lane() -> AsyncIterator[OpenLane]:
    entered: list[InProcessSurfaceLane] = []

    async def enter(surface: SurfaceName, backend: object) -> InProcessSurfaceLane:
        lane = await InProcessSurfaceLane(surface, backend).__aenter__()
        entered.append(lane)
        return lane

    yield enter
    for lane in entered:
        await lane.__aexit__(None, None, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_TRACKER), _LANE])
async def test_tracker_create_with_the_same_key_returns_one_ticket(
    name: str, open_lane: OpenLane
) -> None:
    port = await _tracker(name, open_lane)
    first = await port.create_ticket("t", "d", idempotency_key="k")
    assert await port.create_ticket("t", "d", idempotency_key="k") == first


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_TRACKER), _LANE])
async def test_tracker_reports_a_status_for_the_ticket_it_created(
    name: str, open_lane: OpenLane
) -> None:
    port = await _tracker(name, open_lane)
    assert isinstance(port, IssueTrackerPortInterface)
    ticket = await port.create_ticket("t", "d")
    assert ticket and await port.get_ticket_status(ticket)


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_TRACKER), _LANE])
async def test_tracker_status_of_an_unknown_ticket_is_a_key_error(
    name: str, open_lane: OpenLane
) -> None:
    port = await _tracker(name, open_lane)
    with pytest.raises(KeyError):
        await port.get_ticket_status("missing")


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_DOCS), _LANE])
async def test_docs_create_accepts_an_idempotency_key(name: str, open_lane: OpenLane) -> None:
    if name == _LANE:
        backend = InMemoryDocs()
        lane = await open_lane(SurfaceName.DOCS, backend)
        port = cast(DocsPortInterface, lane.port)

        def content(page_id: str) -> str:
            return backend.pages[page_id]["content"]

        settled = lane.settled
    else:
        port, content = _DOCS[name]()
        settled = _nothing_to_wait_for
    page_id = await port.create_page("t", "first", idempotency_key="k")
    await port.update_page(page_id, "second")
    await settled()
    assert page_id and content(page_id) == "second"


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_MESSAGING), _LANE])
async def test_messaging_same_key_is_delivered_once(name: str, open_lane: OpenLane) -> None:
    if name == _LANE:
        backend = InMemoryMessaging()
        lane = await open_lane(SurfaceName.MESSAGING, backend)
        port = cast(MessagingPortInterface, lane.port)

        def delivered() -> int:
            return len(backend.sent)

        settled = lane.settled
    else:
        port, delivered = _MESSAGING[name]()
        settled = _nothing_to_wait_for
    await port.send_message("!room:test", "hello", idempotency_key="k")
    await port.send_message("!room:test", "hello", idempotency_key="k")
    await settled()
    assert delivered() == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [*sorted(_SIEM), _LANE])
async def test_siem_same_key_is_one_document(name: str, open_lane: OpenLane) -> None:
    if name == _LANE:
        backend = InMemorySiem()
        lane = await open_lane(SurfaceName.SIEM, backend)
        port = cast(SiemPortInterface, lane.port)

        def documents() -> int:
            return len(backend.documents)

        settled = lane.settled
    else:
        port, documents = _SIEM[name]()
        settled = _nothing_to_wait_for
    await port.send_event("vibey-audit", {"n": 1}, idempotency_key="k")
    await port.send_event("vibey-audit", {"n": 2}, idempotency_key="k")
    await settled()
    assert documents() == 1


@pytest.mark.parametrize("name", ["memory"])
async def test_cache_ttl_expires_by_the_injected_clock(name: str) -> None:
    now = [100.0]
    cache = InMemoryCache(clock=lambda: now[0])
    await cache.set("k", "v", ttl_seconds=10)
    now[0] += 9.9
    assert await cache.get("k") == "v"
    now[0] += 0.1
    assert await cache.get("k") is None


# Every port has one contract over its in-memory surface -- what an unconfigured vibey runs --
# and, opted in with VIBEY_TEST_*, its real adapter. Only what a port documents is asserted,
# through the port's own methods.
# Each also runs through its surface's lane, in process (`lane`): queued transport is one more
# adapter per port, so it owes the same contract (ADR-0047 section 2).


def _surface(surface: SurfaceName, memory: Callable[[], object]) -> Callable[..., object]:
    @pytest.fixture(params=[*surface_backends(), _LANE])
    async def port(request: pytest.FixtureRequest) -> AsyncIterator[object]:
        if request.param == "memory":
            yield memory()
        elif request.param == _LANE:
            async with InProcessSurfaceLane(surface, memory()) as lane:
                yield lane.port
                await lane.settled()
        else:
            yield RealSurface(os.environ).build(surface.config_table)

    return port


blob = _surface(SurfaceName.BLOB, InMemoryBlob)


@pytest.fixture(params=surface_backends())
def bus(request: pytest.FixtureRequest) -> object:
    """The bus has no lane: it is what the lanes are built on (ADR-0047 section 11)."""
    if request.param == "memory":
        return InMemoryBus()
    return RealSurface(os.environ).build("bus")


config_store = _surface(SurfaceName.CONFIGURATION, InMemoryConfigStore)
docs = _surface(SurfaceName.DOCS, InMemoryDocs)
email = _surface(SurfaceName.EMAIL, InMemoryEmail)
files = _surface(SurfaceName.FILES, InMemoryFiles)
messaging = _surface(SurfaceName.MESSAGING, InMemoryMessaging)
secrets = _surface(SurfaceName.SECRETS, InMemorySecrets)
siem = _surface(SurfaceName.SIEM, InMemorySiem)
sms = _surface(SurfaceName.SMS, InMemorySms)
tracker = _surface(SurfaceName.TRACKER, InMemoryTracker)


@pytest.fixture(params=[*surface_backends(), _LANE])
async def expiring_cache(
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[CachePortInterface, Callable[[str], Awaitable[None]]]]:
    """A cache and a way to wait for a one-second entry of `key` to be gone."""
    if request.param == "real":
        real = cast(CachePortInterface, RealSurface(os.environ).build("cache"))

        async def wait(key: str) -> None:
            for _ in range(50):
                if await real.get(key) is None:
                    return
                await asyncio.sleep(0.1)

        yield real, wait
        return
    now = [0.0]
    clocked = InMemoryCache(clock=lambda: now[0])

    async def advance(key: str) -> None:
        now[0] += 1.0

    if request.param == "memory":
        yield clocked, advance
        return
    async with InProcessSurfaceLane(SurfaceName.CACHE, clocked) as lane:
        port = cast(CachePortInterface, lane.port)

        async def advance_after_the_writes(key: str) -> None:
            await lane.settled()
            await advance(key)

        yield port, advance_after_the_writes


def _name() -> str:
    return f"contract-{uuid4().hex}"


async def test_blob_returns_what_was_put_and_overwrites(blob: BlobPortInterface) -> None:
    key = _name()
    with pytest.raises(FileNotFoundError):
        await blob.get_blob("vibey-contract", key)
    await blob.put_blob("vibey-contract", key, b"one")
    assert await blob.get_blob("vibey-contract", key) == b"one"
    await blob.put_blob("vibey-contract", key, b"two", "text/plain")
    assert await blob.get_blob("vibey-contract", key) == b"two"


async def test_bus_delivers_in_order_and_then_nothing(bus: BusPortInterface) -> None:
    queue, undeclared = _name(), _name()
    assert await bus.consume(undeclared) is None
    await bus.declare_queue(queue, dead_letter=False)
    await bus.declare_queue(queue, dead_letter=False)
    try:
        await bus.publish(queue, {"n": 1})
        await bus.publish(queue, {"n": 2})
        assert await bus.consume(queue) == {"n": 1}
        assert await bus.consume(queue) == {"n": 2}
        assert await bus.consume(queue) is None
    finally:
        await bus.delete_queue(queue)
    await bus.delete_queue(queue)


async def test_cache_holds_the_last_value_until_deleted(
    expiring_cache: tuple[CachePortInterface, Callable[[str], Awaitable[None]]],
) -> None:
    cache, _ = expiring_cache
    key = _name()
    assert await cache.get(key) is None
    await cache.set(key, "one")
    await cache.set(key, "two")
    assert await cache.get(key) == "two"
    await cache.delete(key)
    await cache.delete(key)
    assert await cache.get(key) is None


async def test_cache_entry_with_a_ttl_expires(
    expiring_cache: tuple[CachePortInterface, Callable[[str], Awaitable[None]]],
) -> None:
    cache, pass_the_ttl = expiring_cache
    expiring, kept = _name(), _name()
    await cache.set(expiring, "v", ttl_seconds=1)
    await cache.set(kept, "v", ttl_seconds=1)
    await cache.set(kept, "v")  # set again without a TTL: it no longer expires
    await pass_the_ttl(expiring)
    assert await cache.get(expiring) is None
    assert await cache.get(kept) == "v"
    await cache.delete(kept)


async def test_config_store_reads_back_what_it_created(
    config_store: ConfigStorePortInterface,
) -> None:
    key = _name()
    await config_store.create_config(key, "value")
    assert await config_store.get_config(key) == "value"


async def test_secrets_reads_back_what_was_stored(secrets: SecretsPortInterface) -> None:
    key = _name()
    await secrets.set_secret(key, "s3cret")
    assert await secrets.get_secret(key) == "s3cret"


async def test_files_downloads_what_was_uploaded(files: FilesPortInterface) -> None:
    path = _name()
    assert await files.upload_file(path, b"payload")
    assert await files.download_file(path) == b"payload"


async def test_tracker_knows_the_status_of_a_created_ticket(
    tracker: IssueTrackerPortInterface,
) -> None:
    ticket = await tracker.create_ticket(_name(), "contract")
    assert ticket
    assert await tracker.get_ticket_status(ticket)


async def test_docs_updates_a_page_it_created(docs: DocsPortInterface) -> None:
    page = await docs.create_page(_name(), "first")
    assert page
    await docs.update_page(page, "second")


async def test_email_is_accepted(email: EmailPortInterface) -> None:
    to = "ops@example.org"
    if not isinstance(email, InMemoryEmail | QueuedEmail):
        (to,) = RealSurface(os.environ).require("email", "to")
    assert await email.send_email(to, "vibey contract", "body") is None


async def test_sms_is_accepted(sms: SmsPortInterface) -> None:
    to = "+15550100"
    if not isinstance(sms, InMemorySms | QueuedSms):
        (to,) = RealSurface(os.environ).require("sms", "to")
    assert await sms.send_sms(to, "vibey contract") is None


async def test_message_is_accepted(messaging: MessagingPortInterface) -> None:
    room = "!room:test"
    if not isinstance(messaging, InMemoryMessaging | QueuedMessaging):
        (room,) = RealSurface(os.environ).require("messaging", "room_id")
    assert await messaging.send_message(room, "vibey contract") is None


async def test_audit_event_is_accepted(siem: SiemPortInterface) -> None:
    assert await siem.send_event("vibey-contract", {"contract": _name()}) is None


# No port documents which error an absent value raises, so the lane is held to the in-memory
# surface's own: whatever it raises directly, the same type crosses the lane.
_ABSENT: dict[str, tuple[SurfaceName, Callable[[], object], str, str]] = {
    "secret": (SurfaceName.SECRETS, InMemorySecrets, "get_secret", "absent"),
    "config": (SurfaceName.CONFIGURATION, InMemoryConfigStore, "get_config", "absent"),
    "file": (SurfaceName.FILES, InMemoryFiles, "download_file", "absent"),
}


async def _outcome(port: object, method: str, key: str) -> tuple[str, object]:
    try:
        return "returned", await getattr(port, method)(key)
    except Exception as error:  # noqa: BLE001 -- the type is what is being compared
        return "raised", type(error)


@pytest.mark.parametrize("name", sorted(_ABSENT))
@pytest.mark.parametrize("through", [_LANE])
async def test_an_absent_value_fails_the_same_way_through_the_lane(
    through: str, name: str, open_lane: OpenLane
) -> None:
    surface, memory, method, key = _ABSENT[name]
    lane = await open_lane(surface, memory())
    assert await _outcome(lane.port, method, key) == await _outcome(memory(), method, key)
