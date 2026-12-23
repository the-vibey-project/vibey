# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The BookStack adapter takes a create key it cannot send (ADR-0047 lane S05)."""

from __future__ import annotations

import pytest

from tests.fakes.http import InMemoryHttpServer
from vibey.infrastructure.engine.services.book_stack_docs_adapter import BookStackDocsAdapter
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs

PAGES = "https://docs.test/api/pages"


def _adapter(server: InMemoryHttpServer, **kwargs: float) -> BookStackDocsAdapter:
    return BookStackDocsAdapter(
        url="https://docs.test", token_id="i", token_secret="s", opener=server, **kwargs
    )


async def test_bookstack_create_sends_no_key_field() -> None:
    server = InMemoryHttpServer()
    server.route("POST", PAGES, body={"id": 7})

    assert await _adapter(server).create_page("t", "c", idempotency_key="k") == "7"
    await _adapter(server).create_page("t", "c")

    assert server.json(0) == server.json(1)


@pytest.mark.parametrize("timeout", [0.0, -1.0])
def test_bookstack_refuses_a_non_positive_timeout(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout must be positive"):
        _adapter(InMemoryHttpServer(), timeout=timeout)


async def test_in_memory_docs_does_not_deduplicate_and_records_keys() -> None:
    docs = InMemoryDocs()

    first = await docs.create_page("t", "c", idempotency_key="k")
    again = await docs.create_page("t", "c", idempotency_key="k")
    keyless = await docs.create_page("t", "c")

    assert len({first, again, keyless}) == len(docs.pages) == 3
    assert docs.create_keys == {first: "k", again: "k", keyless: None}
