# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two notification transports, including the paths that fire without an
injected seam -- those are the ones that run in production."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from uuid import UUID

import pytest

from tests.fakes.sockets import InMemoryPinnedConnections, StaticResolver
from vibey.infrastructure.engine.models.notification_event import NotificationEvent
from vibey.infrastructure.engine.models.notification_kind import NotificationKind
from vibey.infrastructure.engine.services.webhook_publisher import WebhookPublisher

PROJECT_ID = UUID("11111111-2222-3333-4444-555555555555")


def _event() -> NotificationEvent:
    return NotificationEvent(
        kind=NotificationKind.HUMAN_GATE_RAISED,
        project_id=PROJECT_ID,
        title="Gate raised",
        message='needs a "decision"',
    )


PUBLIC_IP = "93.184.216.34"


def _publisher(
    connections: InMemoryPinnedConnections | None = None, resolver: StaticResolver | None = None
) -> WebhookPublisher:
    """The real publisher, resolving from a table and connecting to nothing."""
    return WebhookPublisher(
        resolver=resolver or StaticResolver({"example.test": [PUBLIC_IP]}),
        connections=connections or InMemoryPinnedConnections(),
    )


# --- webhook -----------------------------------------------------------------


def test_the_signature_is_hmac_sha256_over_the_exact_bytes_sent() -> None:
    """A receiver recomputes over the body it got, so the signed bytes and the
    posted bytes have to be the same object, not the same dict re-serialised."""
    sent: dict[str, Any] = {}

    def capture(url: str, body: bytes, headers: dict[str, str]) -> bool:
        sent.update(url=url, body=body, headers=headers)
        return True

    publisher = WebhookPublisher(http_post_fn=capture)
    asyncio.run(publisher.publish(_event(), "https://example.test/hook", secret="s3cret"))

    expected = publisher.compute_signature(sent["body"], "s3cret")
    assert sent["headers"]["X-Vibey-Signature"] == expected
    assert expected.startswith("sha256=")
    assert json.loads(sent["body"])["title"] == "Gate raised"


def test_no_secret_means_no_signature_header_rather_than_an_empty_one() -> None:
    """An empty signature header reads as "signed, and it did not match"."""
    sent: dict[str, Any] = {}
    publisher = WebhookPublisher(http_post_fn=lambda u, b, h: bool(sent.update(headers=h)) or True)
    asyncio.run(publisher.publish(_event(), "https://example.test/hook"))
    assert "X-Vibey-Signature" not in sent["headers"]


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "ftp://example.test/x", "", "javascript:alert(1)"]
)
def test_the_real_poster_refuses_non_http_schemes(url: str) -> None:
    """The URL comes from project config, so the scheme check is what stops a
    notification from reading a local file or hitting an unexpected protocol."""
    publisher = WebhookPublisher()
    assert publisher._sync_post(url, b"{}", {}, 1.0) is False


def test_a_redirect_status_is_not_counted_as_delivered() -> None:
    """http.client does not follow redirects by default — a 3xx response is not
    in the accepted 2xx set, so a redirect is simply not delivered."""
    connections = InMemoryPinnedConnections(status=301)

    assert _publisher(connections)._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False
    assert len(connections.requests) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://user:pass@example.test/hook",
        "http://example.test:bad/hook",
        "http://localhost/hook",
        "http://service.internal/hook",
    ],
)
def test_the_real_poster_refuses_unsafe_url_shapes(url: str) -> None:
    publisher = WebhookPublisher()
    assert publisher._sync_post(url, b"{}", {}, 1.0) is False


def test_the_real_poster_refuses_dns_failure() -> None:
    connections = InMemoryPinnedConnections()
    publisher = _publisher(connections, StaticResolver(fail=OSError("DNS unavailable")))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False
    assert connections.pins == []


def test_the_real_poster_refuses_empty_dns_answer() -> None:
    connections = InMemoryPinnedConnections()
    publisher = _publisher(connections, StaticResolver({"example.test": []}))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False
    assert connections.pins == []


def test_the_real_poster_refuses_malformed_dns_answer() -> None:
    connections = InMemoryPinnedConnections()
    publisher = _publisher(connections, StaticResolver({"example.test": ["not-an-address"]}))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False
    assert connections.pins == []


def test_the_real_poster_reports_failure_rather_than_raising() -> None:
    """A notification that cannot be delivered must not take the run with it."""
    publisher = _publisher(InMemoryPinnedConnections(fail=OSError("network is down")))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False


@pytest.mark.parametrize(
    ("status", "delivered"), [(200, True), (204, True), (301, False), (500, False)]
)
def test_only_success_statuses_count_as_delivered(status: int, delivered: bool) -> None:
    publisher = _publisher(InMemoryPinnedConnections(status=status))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is delivered


def test_dns_rebinding_cannot_reconnect_to_a_different_address() -> None:
    """The name is resolved once, and the address that was validated is the one the
    connection is pinned to, so a second answer cannot steer it somewhere private."""
    resolver = StaticResolver({"example.test": [PUBLIC_IP]})
    connections = InMemoryPinnedConnections()

    assert _publisher(connections, resolver)._sync_post("http://example.test/hook", b"{}", {}, 1.0)
    assert connections.pins == [("http", "example.test", 80, PUBLIC_IP)]
    assert resolver.queries == [("example.test", 80)]


def test_a_url_with_query_string_is_delivered_to_the_pinned_ip() -> None:
    """A webhook URL that already carries a query string preserves it — the
    path reconstruction in _sync_post must not drop it."""
    connections = InMemoryPinnedConnections()

    result = _publisher(connections)._sync_post(
        "https://example.test/hook?token=secret", b"{}", {}, 1.0
    )

    assert result is True
    assert [path for _, path, _, _ in connections.requests] == ["/hook?token=secret"]


@pytest.mark.parametrize("url", ["http://127.0.0.1/hook", "http://169.254.169.254/latest"])
def test_the_real_poster_refuses_private_destinations(url: str) -> None:
    publisher = WebhookPublisher()
    assert publisher._sync_post(url, b"{}", {}, 1.0) is False


def test_publish_without_an_injected_poster_uses_the_real_one() -> None:
    connections = InMemoryPinnedConnections()

    assert asyncio.run(_publisher(connections).publish(_event(), "https://example.test/hook"))
    assert connections.pins == [("https", "example.test", 443, PUBLIC_IP)]


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "169.254.169.254"])
def test_a_name_that_resolves_privately_is_refused(ip: str) -> None:
    connections = InMemoryPinnedConnections()
    publisher = _publisher(connections, StaticResolver({"example.test": [PUBLIC_IP, ip]}))

    assert publisher._sync_post("https://example.test/hook", b"{}", {}, 1.0) is False
    assert connections.pins == []
