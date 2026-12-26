# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The polite fetcher against a loopback server: identified, robots first, rate limited (#840)."""

from __future__ import annotations

import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from tests.fakes.system import FakeMonotonicClock
from vibey.domain.explorer.models.fetch_policy import FetchPolicy
from vibey.domain.explorer.models.fetch_result import FetchResult
from vibey.infrastructure.explorer.services.interfaces.polite_fetcher_interface import (
    PoliteFetcherInterface,
)
from vibey.infrastructure.explorer.services.polite_fetcher import PoliteFetcher

AGENT = "vibey-explorer/0.1 (+https://example.org/bot)"
ROBOTS = "User-agent: *\nDisallow: /private\n"


class _Site(ThreadingHTTPServer):
    """A loopback site: a route is (status, body, headers), and every request is logged."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.routes: dict[str, tuple[int, bytes, dict[str, str]]] = {
            "/robots.txt": (200, ROBOTS.encode(), {}),
            "/open": (200, b"hello", {}),
        }
        self.log: list[tuple[str, str]] = []

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Handler(BaseHTTPRequestHandler):
    server: _Site

    def do_GET(self) -> None:
        self.server.log.append((self.path, self.headers.get("User-Agent", "")))
        status, body, headers = self.server.routes.get(self.path, (404, b"", {}))
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        return None


@pytest.fixture
def site() -> Iterator[_Site]:
    server = _Site()
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def _policy(**changes: Any) -> FetchPolicy:
    fields: dict[str, Any] = {
        "user_agent": AGENT,
        "requests_per_minute": 60.0,
        "burst": 100,
        "timeout_seconds": 5.0,
        "max_bytes": 1000,
    }
    return FetchPolicy(**{**fields, **changes})


def test_every_request_identifies_the_fetcher(site: _Site) -> None:
    fetcher = PoliteFetcher(_policy())

    result = fetcher.fetch(f"{site.base}/open")

    assert isinstance(fetcher, PoliteFetcherInterface)
    assert result == FetchResult(f"{site.base}/open", True, 200, b"hello", "")
    assert site.log == [("/robots.txt", AGENT), ("/open", AGENT)]


def test_a_path_robots_disallows_is_never_requested(site: _Site) -> None:
    result = PoliteFetcher(_policy()).fetch(f"{site.base}/private/page?x=1")

    assert result == FetchResult(
        f"{site.base}/private/page?x=1", False, None, b"", "robots.txt disallows this path"
    )
    assert [path for path, _ in site.log] == ["/robots.txt"]


@pytest.mark.parametrize(("status", "allowed"), [(404, True), (403, True), (503, False)])
def test_robots_4xx_allows_and_5xx_disallows_the_host(
    site: _Site, status: int, allowed: bool
) -> None:
    site.routes["/robots.txt"] = (status, b"", {})
    fetcher = PoliteFetcher(_policy())

    assert fetcher.fetch(f"{site.base}/open").allowed is allowed
    assert fetcher.fetch(f"{site.base}/open").allowed is allowed
    assert [path for path, _ in site.log].count("/robots.txt") == 1


def test_an_unreachable_robots_disallows_the_host() -> None:
    server = _Site()
    base = server.base
    server.server_close()

    result = PoliteFetcher(_policy()).fetch(f"{base}/open")

    assert (result.allowed, result.reason) == (False, "robots.txt disallows this path")


def test_robots_redirects_are_followed(site: _Site) -> None:
    site.routes["/robots.txt"] = (301, b"", {"Location": "/rules"})
    site.routes["/rules"] = (200, b"User-agent: *\nDisallow: /open\n", {})

    assert not PoliteFetcher(_policy()).fetch(f"{site.base}/open").allowed


@pytest.mark.parametrize("location", ["/robots.txt", "ftp://example.org/robots.txt"])
def test_robots_redirected_nowhere_useful_disallows_the_host(site: _Site, location: str) -> None:
    site.routes["/robots.txt"] = (302, b"", {"Location": location})

    assert not PoliteFetcher(_policy()).fetch(f"{site.base}/open").allowed


def test_a_page_redirect_is_judged_by_robots_before_it_is_followed(site: _Site) -> None:
    site.routes["/moved"] = (302, b"", {"Location": "/private"})
    site.routes["/also"] = (302, b"", {"Location": "/open"})
    fetcher = PoliteFetcher(_policy())

    refused = fetcher.fetch(f"{site.base}/moved")
    followed = fetcher.fetch(f"{site.base}/also")

    assert (refused.url, refused.allowed) == (f"{site.base}/private", False)
    assert "/private" not in [path for path, _ in site.log]
    assert followed == FetchResult(f"{site.base}/open", True, 200, b"hello", "")


def test_a_redirect_loop_and_a_redirect_without_a_target_are_reported(site: _Site) -> None:
    site.routes["/loop"] = (302, b"", {"Location": "/loop"})
    site.routes["/nowhere"] = (302, b"", {})
    fetcher = PoliteFetcher(_policy())

    loop = fetcher.fetch(f"{site.base}/loop")

    assert (loop.status, loop.reason) == (None, "more than 5 redirects")
    assert fetcher.fetch(f"{site.base}/nowhere").reason == "HTTP 302"


@pytest.mark.parametrize(
    "url", ["ftp://example.org/x", "file:///etc/hosts", "http://", "http://[half"]
)
def test_non_http_urls_are_refused(url: str) -> None:
    result = PoliteFetcher(_policy()).fetch(url)

    assert result == FetchResult(url, False, None, b"", "only http and https are fetched")


def test_http_errors_oversize_bodies_and_unreachable_pages_are_reported(site: _Site) -> None:
    site.routes["/big"] = (200, b"x" * 1001, {})
    fetcher = PoliteFetcher(_policy())

    missing = fetcher.fetch(f"{site.base}/missing")
    big = fetcher.fetch(f"{site.base}/big")

    assert (missing.status, missing.reason) == (404, "HTTP 404")
    assert (big.status, big.body, big.reason) == (200, b"", "body is larger than 1000 bytes")


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (urllib.error.URLError("no route"), "unreachable: no route"),
        (TimeoutError("timed out"), "unreachable: timed out"),
    ],
)
def test_a_page_that_cannot_be_reached_is_reported_not_raised(
    error: Exception, reason: str
) -> None:
    def opener(request: urllib.request.Request, *, timeout: float) -> Any:
        if request.full_url.endswith("/robots.txt"):
            raise urllib.error.HTTPError(request.full_url, 404, "none", None, None)  # type: ignore[arg-type]
        raise error

    result = PoliteFetcher(_policy(), opener=opener).fetch("https://example.org/x")

    assert result == FetchResult("https://example.org/x", True, None, b"", reason)


def test_the_bucket_makes_the_caller_wait_per_host(site: _Site) -> None:
    other = _Site()
    thread = threading.Thread(target=other.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    clock = FakeMonotonicClock()
    fetcher = PoliteFetcher(_policy(burst=2), clock=clock, sleep=clock.sleep)
    try:
        fetcher.fetch(f"{site.base}/open")  # robots.txt and the page spend both tokens
        assert clock.slept == []
        fetcher.fetch(f"{site.base}/open")
        assert clock.slept == [1.0]
        clock.now += 1.0
        fetcher.fetch(f"{site.base}/open")
        assert clock.slept == [1.0]
        fetcher.fetch(f"{other.base}/open")  # another host has its own bucket
        assert clock.slept == [1.0]
    finally:
        other.shutdown()
        thread.join()
        other.server_close()
