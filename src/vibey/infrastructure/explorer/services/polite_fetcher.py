# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A polite fetcher: robots.txt, a per-host token bucket, and a named user agent (#840).

Three courtesies, on every request: it says who it is, it waits its turn (robots.txt and the
page both take a token from their host's bucket), and it asks the host's robots.txt first. Per
RFC 9309 a 4xx robots.txt allows everything, and a 5xx or unreachable one refuses the host
until a new fetcher is made. Redirects are followed here, one hop at a time, so that each
target is judged and rate limited like any other URL.

Nothing is stored beyond robots rules, and no private details are gathered (SD-01 §1). It does
not check that a host is a public address: before it is given URLs taken from outside sources,
it has to be composed with the family's guarded connector.
"""

from __future__ import annotations

import http.client
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from vibey.domain.explorer.models.fetch_policy import FetchPolicy
from vibey.domain.explorer.models.fetch_result import FetchResult
from vibey.domain.explorer.services.robots_rules import RobotsRules
from vibey.infrastructure.bootstrap.services.token_bucket import TokenBucket
from vibey.infrastructure.explorer.services.interfaces.polite_fetcher_interface import (
    PoliteFetcherInterface,
)
from vibey.infrastructure.explorer.services.redirect_refusal import RedirectRefusal


class PoliteFetcher(PoliteFetcherInterface):
    """One fetcher, one policy. `opener`, `clock` and `sleep` are the outside world."""

    MAX_REDIRECTS = 5
    ROBOTS_MAX_BYTES = 500 * 1024
    """RFC 9309 asks a crawler to read at least 500 KiB of a robots.txt."""

    def __init__(
        self,
        policy: FetchPolicy,
        *,
        opener: Callable[..., Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._policy = policy
        self._open = opener or urllib.request.build_opener(RedirectRefusal).open
        self._clock = clock
        self._sleep = sleep
        self._buckets: dict[str, TokenBucket] = {}
        self._robots: dict[str, RobotsRules] = {}

    def fetch(self, url: str) -> FetchResult:
        for _ in range(self.MAX_REDIRECTS + 1):
            parts = self._split(url)
            if parts is None:
                return FetchResult(url, False, None, b"", "only http and https are fetched")
            path = urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, ""))
            if not self._rules(f"{parts.scheme}://{parts.netloc}").allowed(path):
                return FetchResult(url, False, None, b"", "robots.txt disallows this path")
            result, location = self._request(url, self._policy.max_bytes)
            if location:
                url = urllib.parse.urljoin(url, location)
                continue
            if len(result.body) > self._policy.max_bytes:
                reason = f"body is larger than {self._policy.max_bytes} bytes"
                return FetchResult(url, True, result.status, b"", reason)
            return result
        return FetchResult(url, True, None, b"", f"more than {self.MAX_REDIRECTS} redirects")

    def _rules(self, origin: str) -> RobotsRules:
        if origin not in self._robots:
            self._robots[origin] = self._read_robots(f"{origin}/robots.txt")
        return self._robots[origin]

    def _read_robots(self, url: str) -> RobotsRules:
        for _ in range(self.MAX_REDIRECTS + 1):
            result, location = self._request(url, self.ROBOTS_MAX_BYTES)
            if location:
                url = urllib.parse.urljoin(url, location)
                if self._split(url) is None:
                    break
                continue
            status = result.status or 0
            if 200 <= status < 300:
                text = result.body[: self.ROBOTS_MAX_BYTES].decode("utf-8", "replace")
                return RobotsRules.from_text(text, self._policy.user_agent)
            if 400 <= status < 500:
                return RobotsRules()
            break
        return RobotsRules.disallow_all()

    def _request(self, url: str, limit: int) -> tuple[FetchResult, str]:
        """One request: its result, and where it redirected to (else empty). At most one byte
        past `limit` is read, which is how the caller knows the body was longer."""
        self._wait(urllib.parse.urlsplit(url).netloc.lower())
        request = urllib.request.Request(url, headers={"User-Agent": self._policy.user_agent})
        try:
            with self._open(request, timeout=self._policy.timeout_seconds) as response:
                body = response.read(limit + 1)
                return FetchResult(url, True, response.status, body, ""), ""
        except urllib.error.HTTPError as error:
            error.close()
            location = error.headers.get("Location", "") if 300 <= error.code < 400 else ""
            return FetchResult(url, True, error.code, b"", f"HTTP {error.code}"), location
        except urllib.error.URLError as error:
            return FetchResult(url, True, None, b"", f"unreachable: {error.reason}"), ""
        except (OSError, ValueError, http.client.HTTPException) as error:
            return FetchResult(url, True, None, b"", f"unreachable: {error}"), ""

    def _wait(self, host: str) -> None:
        bucket = self._buckets.get(host)
        if bucket is None:
            bucket = self._buckets[host] = TokenBucket(
                budget=self._policy.burst,
                refill_per_second=self._policy.requests_per_minute / 60,
                name="explorer",
                clock=self._clock,
            )
        while not bucket.consume():
            self._sleep(bucket.wait_seconds())

    @staticmethod
    def _split(url: str) -> urllib.parse.SplitResult | None:
        """`url` in parts when it is an http(s) URL with a host, else None."""
        try:
            parts = urllib.parse.urlsplit(url)
        except ValueError:
            return None
        return parts if parts.scheme in ("http", "https") and parts.netloc else None
