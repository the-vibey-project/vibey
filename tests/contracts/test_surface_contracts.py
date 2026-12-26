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

from collections.abc import Callable

import pytest

from tests.fakes.http import InMemoryHttpServer
from tests.fakes.recording_opener import RecordingOpener
from tests.fakes.smtp import InMemorySmtpServer
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.infrastructure.engine.services.book_stack_docs_adapter import BookStackDocsAdapter
from vibey.infrastructure.engine.services.forward_email_adapter import ForwardEmailAdapter
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.jira_tracker_adapter import JiraTrackerAdapter
from vibey.infrastructure.engine.services.kannel_sms_adapter import KannelSmsAdapter
from vibey.infrastructure.engine.services.matrix_messaging_adapter import MatrixMessagingAdapter
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter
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


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_TRACKER))
async def test_tracker_create_with_the_same_key_returns_one_ticket(name: str) -> None:
    port = _TRACKER[name]()
    first = await port.create_ticket("t", "d", idempotency_key="k")
    assert await port.create_ticket("t", "d", idempotency_key="k") == first


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_TRACKER))
async def test_tracker_reports_a_status_for_the_ticket_it_created(name: str) -> None:
    port = _TRACKER[name]()
    assert isinstance(port, IssueTrackerPortInterface)
    ticket = await port.create_ticket("t", "d")
    assert ticket and await port.get_ticket_status(ticket)


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_TRACKER))
async def test_tracker_status_of_an_unknown_ticket_is_a_key_error(name: str) -> None:
    with pytest.raises(KeyError):
        await _TRACKER[name]().get_ticket_status("missing")


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_DOCS))
async def test_docs_create_accepts_an_idempotency_key(name: str) -> None:
    port, content = _DOCS[name]()
    page_id = await port.create_page("t", "first", idempotency_key="k")
    await port.update_page(page_id, "second")
    assert page_id and content(page_id) == "second"


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_MESSAGING))
async def test_messaging_same_key_is_delivered_once(name: str) -> None:
    port, delivered = _MESSAGING[name]()
    await port.send_message("!room:test", "hello", idempotency_key="k")
    await port.send_message("!room:test", "hello", idempotency_key="k")
    assert delivered() == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("name", sorted(_SIEM))
async def test_siem_same_key_is_one_document(name: str) -> None:
    port, documents = _SIEM[name]()
    await port.send_event("vibey-audit", {"n": 1}, idempotency_key="k")
    await port.send_event("vibey-audit", {"n": 2}, idempotency_key="k")
    assert documents() == 1
