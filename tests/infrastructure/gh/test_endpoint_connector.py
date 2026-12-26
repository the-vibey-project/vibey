# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One attempt at one endpoint, timed (#798). Every socket here is bound to 127.0.0.1."""

import http.server
import socket
import threading

import pytest

from vibey.infrastructure.gh.models.endpoint import Endpoint
from vibey.infrastructure.gh.services.endpoint_connector import EndpointConnector
from vibey.infrastructure.gh.services.interfaces.endpoint_connector_interface import (
    EndpointConnectorInterface,
)


class _Missing(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


def _no_clock() -> float:
    pytest.fail("no attempt should be timed")


def test_the_connector_declares_its_seam() -> None:
    assert isinstance(EndpointConnector(), EndpointConnectorInterface)


@pytest.mark.parametrize(
    ("text", "endpoint"),
    [
        ("tcp://db.example:5432", Endpoint("tcp", "db.example", 5432, "/")),
        ("https://git.example", Endpoint("https", "git.example", 443, "/")),
        (
            "http://127.0.0.1:8080/healthz?deep=1",
            Endpoint("http", "127.0.0.1", 8080, "/healthz?deep=1"),
        ),
        ("HTTPS://Git.Example/x", Endpoint("https", "git.example", 443, "/x")),
        ("http://git.example", Endpoint("http", "git.example", 80, "/")),
    ],
)
def test_endpoints_parse_into_scheme_host_port_and_path(text: str, endpoint: Endpoint) -> None:
    assert EndpointConnector.parse(text) == endpoint


@pytest.mark.parametrize(
    "text",
    [
        "tcp://db.example",
        "ftp://host:21",
        "https://",
        "db.example:5432",
        "tcp://host:99999",
        "tcp://host:0",
    ],
)
def test_what_is_not_an_endpoint_is_refused(text: str) -> None:
    assert EndpointConnector.parse(text) is None


def test_a_listening_tcp_port_answers_and_a_closed_one_does_not() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        ticks = iter([10.0, 10.25])
        connector = EndpointConnector(clock=lambda: next(ticks))

        assert connector.attempt(f"tcp://127.0.0.1:{port}", timeout_s=2.0) == 0.25
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        closed = unused.getsockname()[1]

    assert EndpointConnector().attempt(f"tcp://127.0.0.1:{closed}", timeout_s=2.0) is None


def test_an_http_endpoint_answers_with_any_status() -> None:
    server = http.server.HTTPServer(("127.0.0.1", 0), _Missing)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/healthz"
        elapsed = EndpointConnector().attempt(url, timeout_s=2.0)
    finally:
        thread.join(timeout=5)
        server.server_close()

    assert elapsed is not None and elapsed >= 0


def test_an_https_endpoint_that_breaks_the_handshake_is_lost() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        thread = threading.Thread(target=lambda: listener.accept()[0].close(), daemon=True)
        thread.start()

        assert EndpointConnector().attempt(f"https://127.0.0.1:{port}", timeout_s=2.0) is None
        thread.join(timeout=5)


def test_an_unparsable_endpoint_is_lost_without_timing_anything() -> None:
    assert EndpointConnector(clock=_no_clock).attempt("tcp://nowhere", timeout_s=1.0) is None


def test_a_host_no_resolver_can_encode_is_lost_not_raised() -> None:
    host = "a" * 70  # longer than one DNS label may be

    assert EndpointConnector().attempt(f"tcp://{host}:1", timeout_s=1.0) is None
