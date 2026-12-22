# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory HTTP server behind the opener seam, and the scripted Ollama transport (#416)."""

import io
import urllib.error
import urllib.request

import pytest

from tests.fakes.http import InMemoryHttpServer, ScriptedOllamaTransport
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)

URL = "http://svc.test/a"


def _get(url: str = URL) -> urllib.request.Request:
    return urllib.request.Request(url)


def test_exact_route_answers_and_records_the_request() -> None:
    server = InMemoryHttpServer()
    server.route("PUT", URL, status=201, body=b"made", headers={"ETag": "x"})
    request = urllib.request.Request(URL, data=b'{"k": 1}', method="PUT")
    request.add_header("X-Token", "t")

    with server(request, timeout=3) as response:
        assert (response.status, response.read(), response.headers["ETag"]) == (201, b"made", "x")

    (seen,) = server.requests
    assert (seen.method, seen.url, seen.body, seen.timeout) == ("PUT", URL, b'{"k": 1}', 3)
    assert seen.headers["x-token"] == "t"
    assert server.json(0) == {"k": 1}


def test_answers_are_consumed_in_order_and_the_last_repeats() -> None:
    server = InMemoryHttpServer()
    server.route("GET", URL, body="one")
    server.route("GET", URL, body="two")

    assert [server(_get()).read() for _ in range(3)] == [b"one", b"two", b"two"]


def test_prefix_route_and_exact_precedence() -> None:
    server = InMemoryHttpServer()
    server.route_prefix("GET", "http://svc.test/", body="short")
    server.route_prefix("GET", "http://svc.test/a/", body="long")
    server.route("GET", URL, body="exact")

    assert server(_get()).read() == b"exact"
    assert server(_get("http://svc.test/a/b")).read() == b"long"
    assert server(_get("http://svc.test/z")).read() == b"short"


def test_status_4xx_raises_http_error_with_the_body() -> None:
    server = InMemoryHttpServer()
    server.route("GET", URL, status=404, body=b"gone")

    with pytest.raises(urllib.error.HTTPError) as raised:
        server(_get())

    assert (raised.value.code, raised.value.reason) == (404, "Not Found")
    assert raised.value.read() == b"gone"


def test_unrouted_and_unreachable_raise_url_error() -> None:
    server = InMemoryHttpServer()
    server.route("GET", URL)
    server.unreachable("http://down.test", "no answer")

    with pytest.raises(urllib.error.URLError, match="no route for POST"):
        server(urllib.request.Request(URL, data=b""))
    with pytest.raises(urllib.error.URLError, match="no answer"):
        server(_get("http://down.test/x"))


def test_mapping_body_is_json_and_a_handler_answers_from_the_request() -> None:
    server = InMemoryHttpServer()
    server.route("GET", URL, body={"a": 1})
    server.handler("POST", URL, lambda seen: (200, (seen.body or b"")[::-1]))

    assert server(_get()).read() == b'{"a": 1}'
    assert server(urllib.request.Request(URL, data=io.BytesIO(b"ab").read())).read() == b"ba"


def test_urlopen_satisfies_the_seam() -> None:
    assert isinstance(urllib.request.urlopen, UrlOpenerInterface)
    assert isinstance(InMemoryHttpServer(), UrlOpenerInterface)


async def test_scripted_ollama_transport_answers_in_order_and_records() -> None:
    transport = ScriptedOllamaTransport({"n": 1}, {"n": 2})

    answers = [await transport.post_json("u", {"q": 1}, timeout=9) for _ in range(3)]

    assert answers == [{"n": 1}, {"n": 2}, {"n": 2}]
    assert transport.calls[0] == ("u", {"q": 1}, 9)
