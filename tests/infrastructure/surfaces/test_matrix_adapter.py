# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A caller's key is Matrix's transaction id (ADR-0047 lane S06)."""

from __future__ import annotations

import pytest

from tests.fakes.http import InMemoryHttpServer
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.matrix_messaging_adapter import MatrixMessagingAdapter

SEND = "https://matrix.test/_matrix/client/v3/rooms/!room:test/send/m.room.message/"


def _server() -> InMemoryHttpServer:
    server = InMemoryHttpServer()
    server.route_prefix("PUT", SEND, body={"event_id": "$e"})
    return server


def _adapter(server: InMemoryHttpServer, **kwargs: float) -> MatrixMessagingAdapter:
    return MatrixMessagingAdapter(url="https://matrix.test", token="t", opener=server, **kwargs)


async def test_matrix_key_becomes_the_transaction_id() -> None:
    server = _server()

    await _adapter(server).send_message("!room:test", "m", idempotency_key="op.1:a/b")
    await _adapter(server).send_message("!room:test", "m", idempotency_key="op.1:a/b")

    assert [seen.url for seen in server.requests] == [f"{SEND}vibey-op.1%3Aa%2Fb"] * 2


async def test_matrix_without_a_key_mints_a_fresh_transaction_id_per_send() -> None:
    server = _server()

    await _adapter(server).send_message("!room:test", "m")
    await _adapter(server).send_message("!room:test", "m")

    assert len({seen.url for seen in server.requests}) == 2


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [({}, Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS), ({"timeout": 2.5}, 2.5)],
)
async def test_matrix_passes_the_timeout(kwargs: dict[str, float], expected: float) -> None:
    server = _server()

    await _adapter(server, **kwargs).send_message("!room:test", "m")

    assert server.requests[0].timeout == expected


@pytest.mark.parametrize("timeout", [0.0, -1.0])
def test_matrix_refuses_a_non_positive_timeout(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout must be positive"):
        _adapter(InMemoryHttpServer(), timeout=timeout)


async def test_in_memory_messaging_delivers_a_keyed_message_once() -> None:
    messaging = InMemoryMessaging()

    await messaging.send_message("c", "m", idempotency_key="a")
    await messaging.send_message("c", "m", idempotency_key="a")
    await messaging.send_message("c", "m", idempotency_key="b")
    await messaging.send_message("c", "m")
    await messaging.send_message("c", "m")

    assert len(messaging.sent) == 4
