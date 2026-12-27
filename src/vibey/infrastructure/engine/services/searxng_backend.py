# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any, ClassVar

from vibey.infrastructure.engine.models.deadline_exceeded import DeadlineExceeded
from vibey.infrastructure.engine.models.search_hit import SearchHit
from vibey.infrastructure.engine.services.bounded_request import BoundedRequest
from vibey.infrastructure.engine.services.guarded_opener import GuardedOpener
from vibey.infrastructure.engine.services.interfaces.searxng_backend_interface import (
    SearxngBackendInterface,
)
from vibey.infrastructure.engine.services.search import Search


class SearxngBackend(SearxngBackendInterface):
    """A SearXNG's JSON API: no key, and on loopback the queries stay on your machine.

    Nothing listening at the address is believed until it proves it is a SearXNG: a GET of its
    `/config` (no query, no secret, no redirect) must answer SearXNG's JSON, with a string
    `instance_name` and `version` and lists of `engines` and `categories`, and, when an instance
    is expected (`VIBEY_SEARXNG_INSTANCE`), that `instance_name`. Anything else -- another
    program on the port, HTML, other JSON, an answer that came from anywhere but `/config` --
    is "something other than SearXNG", a failure like any other, and its search results are
    never read. A proof is kept for the whole process, per address and expected instance, for
    `identity_ttl_seconds`: a SearXNG replaced within that window is believed until it ends. A
    refusal is never kept.

    An empty answer is a failure only when SearXNG could not have answered: it has no engine
    enabled for general queries (`SEARCH_CATEGORY`), or every such engine is among those it
    reports unresponsive. An empty
    answer with some engines unresponsive is a partial answer, and stays the answer: the query
    does not leave the machine for it."""

    name = "searxng"
    _verified: ClassVar[dict[tuple[str, str | None], tuple[float, frozenset[str]]]] = {}
    _verifying: ClassVar[threading.Lock] = threading.Lock()

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = Search.DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
        instance: str | None = None,
        identity_ttl_seconds: float = Search.DEFAULT_IDENTITY_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._opener = opener if opener is not None else GuardedOpener(base_url)
        self._instance = instance
        self._ttl = identity_ttl_seconds
        self._clock = clock

    def search(self, query: str, limit: int) -> list[SearchHit]:
        enabled = self._believe()
        url = f"{self._base}/search?" + urllib.parse.urlencode({"q": query, "format": "json"})
        request = urllib.request.Request(url, headers={"Accept": "application/json"})  # nosec B310
        body = Search._get_json(self._opener, request, self._timeout, self.name)
        results = body.get("results")
        if not isinstance(results, list):
            raise Search._failure(self.name, "did not answer with a results list")
        if not results:
            self._check_empty(enabled, body.get("unresponsive_engines"))
        hits = [
            hit
            for item in results
            if isinstance(item, dict)
            and (hit := Search._hit(item.get("title"), item.get("url"), item.get("content")))
        ]
        return hits[:limit]

    def health(self) -> str | None:
        """None when a SearXNG (the expected one, when one is expected) answers here, else why
        not. Always asked afresh, for `vibey doctor`; it never raises."""
        return self._identify()

    @staticmethod
    def is_impostor(reason: str) -> bool:
        """Whether `reason` says something answered that is not (our) SearXNG."""
        return reason.startswith((Search.IMPOSTOR, Search.STRANGER))

    def _check_empty(self, enabled: frozenset[str], unresponsive: object) -> None:
        """Raise when an empty answer means SearXNG could not answer at all."""
        if not enabled:
            raise Search._failure(
                self.name, f"has no engine enabled for {Search.SEARCH_CATEGORY} queries"
            )
        # SearXNG lists each as `[name, why]`; anything else in the list names no engine.
        failed = {
            entry[0]
            for entry in (unresponsive if isinstance(unresponsive, list) else [])
            if isinstance(entry, list) and entry and isinstance(entry[0], str)
        }
        if enabled <= failed:
            raise Search._failure(
                self.name, f"every engine it asked failed ({len(enabled)} unresponsive)"
            )

    def _believe(self) -> frozenset[str]:
        """The engines the proved SearXNG has enabled; raises when it is not proved."""
        key = (self._base, self._instance)
        with self._verifying:
            kept = self._verified.get(key)
        if kept is not None and self._clock() - kept[0] < self._ttl:
            return kept[1]
        reason, enabled = self._identity()
        if reason is not None:
            raise Search._failure(self.name, reason)
        with self._verifying:
            self._verified[key] = (self._clock(), enabled)
        return enabled

    def _identify(self) -> str | None:
        return self._identity()[0]

    def _identity(self) -> tuple[str | None, frozenset[str]]:
        """Why what answers at `/config` is not (our) SearXNG, or None and its enabled engines."""
        url = f"{self._base}/config"
        request = urllib.request.Request(  # nosec B310 - the configured SearXNG's own address
            url, headers={"Accept": "application/json"}
        )
        none: frozenset[str] = frozenset()
        try:
            answered = BoundedRequest(self._opener).fetch(
                request, deadline=self._timeout, limit=Search._RESPONSE_LIMIT
            )
        except urllib.error.HTTPError as exc:
            return f"answered HTTP {exc.code}", none
        except DeadlineExceeded:
            return Search._late(self._timeout), none
        except Search._UNREACHABLE as exc:
            return Search._unreachable(exc), none
        if answered.url != url:
            # A same-origin redirect was followed by the opener; the answer is refused here.
            return f"{Search.IMPOSTOR} (its /config redirected)", none
        try:
            config = json.loads(answered.body)
        except Search._UNPARSABLE:
            return f"{Search.IMPOSTOR} (its /config is not JSON)", none
        if not (
            isinstance(config, dict)
            and isinstance(config.get("instance_name"), str)
            and isinstance(config.get("version"), str)
            and isinstance(config.get("engines"), list)
            and isinstance(config.get("categories"), list)
        ):
            return f"{Search.IMPOSTOR} (its /config is not SearXNG's)", none
        if self._instance is not None and config["instance_name"] != self._instance:
            # Neither name is said: the expected one is the person's, the other is untrusted.
            return (
                f"{Search.STRANGER} (its instance_name is not {Search.SEARXNG_INSTANCE_ENV})",
                none,
            )
        enabled = frozenset(
            engine["name"]
            for engine in config["engines"]
            if isinstance(engine, dict)
            and isinstance(engine.get("name"), str)
            and engine.get("enabled", True) is True
            and isinstance(engine.get("categories"), list)
            and Search.SEARCH_CATEGORY in engine["categories"]
        )
        return None, enabled
