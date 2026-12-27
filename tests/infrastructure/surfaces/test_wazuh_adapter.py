# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""With a key, a replayed event is one document in the indexer (ADR-0047 lane S06)."""

from __future__ import annotations

import pytest

from tests.fakes.http import InMemoryHttpServer
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.wazuh_siem_adapter import WazuhSiemAdapter

DOCS = "https://wazuh.test/vibey-audit/_doc"


def _server() -> InMemoryHttpServer:
    server = InMemoryHttpServer()
    server.route_prefix("PUT", DOCS, body={"result": "created"})
    server.route("POST", DOCS, status=201, body={"result": "created"})
    return server


def _adapter(server: InMemoryHttpServer, **kwargs: float) -> WazuhSiemAdapter:
    return WazuhSiemAdapter(url="https://wazuh.test", opener=server, **kwargs)


async def test_wazuh_key_puts_to_the_document_id() -> None:
    server = _server()

    await _adapter(server).send_event("vibey-audit", {"a": 1}, idempotency_key="k")
    await _adapter(server).send_event("vibey-audit", {"a": 1}, idempotency_key="op.1:a/b")

    assert [(seen.method, seen.url) for seen in server.requests] == [
        ("PUT", f"{DOCS}/k"),
        ("PUT", f"{DOCS}/op.1%3Aa%2Fb"),
    ]


async def test_wazuh_without_a_key_posts_as_today() -> None:
    server = _server()

    await _adapter(server).send_event("vibey-audit", {"a": 1})

    assert [(seen.method, seen.url) for seen in server.requests] == [("POST", DOCS)]


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [({}, Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS), ({"timeout": 2.5}, 2.5)],
)
async def test_wazuh_passes_the_timeout(kwargs: dict[str, float], expected: float) -> None:
    server = _server()

    await _adapter(server, **kwargs).send_event("vibey-audit", {}, idempotency_key="k")

    assert server.requests[0].timeout == expected


@pytest.mark.parametrize("timeout", [0.0, -1.0])
def test_wazuh_refuses_a_non_positive_timeout(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout must be positive"):
        _adapter(InMemoryHttpServer(), timeout=timeout)


async def test_in_memory_siem_overwrites_one_document_per_key() -> None:
    siem = InMemorySiem()

    await siem.send_event("i", {"n": 1}, idempotency_key="k")
    await siem.send_event("i", {"n": 2}, idempotency_key="k")
    await siem.send_event("other", {"n": 3}, idempotency_key="k")
    await siem.send_event("i", {"n": 4})

    assert siem.documents == {("i", "k"): {"n": 2}, ("other", "k"): {"n": 3}}
    assert siem.events == [("i", {"n": 1}), ("other", {"n": 3}), ("i", {"n": 4})]
