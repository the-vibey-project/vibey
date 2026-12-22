# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""HTTP in memory: a routed server behind the opener seam, and a scripted Ollama transport."""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from email.message import Message
from http import HTTPStatus


@dataclass(frozen=True, slots=True)
class RecordedRequest:
    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None
    timeout: float | None


class InMemoryHttpResponse:
    def __init__(self, status: int, body: bytes, headers: Mapping[str, str]) -> None:
        self.status = status
        self.headers = dict(headers)
        self._body = io.BytesIO(body)

    def read(self, limit: int = -1) -> bytes:
        return self._body.read(limit)

    def __iter__(self) -> Iterator[bytes]:
        return iter(self._body)

    def __enter__(self) -> InMemoryHttpResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


Answer = Callable[[RecordedRequest], tuple[int, bytes, Mapping[str, str]]]


class InMemoryHttpServer:
    """Implements `UrlOpenerInterface`. Exact routes win over prefix routes, longest first.

    A request no route matches is an unreachable server, so a wrong path fails its test.
    """

    def __init__(self) -> None:
        self._exact: dict[tuple[str, str], list[Answer]] = {}
        self._prefixes: dict[tuple[str, str], list[Answer]] = {}
        self._unreachable: dict[str, str] = {}
        self.requests: list[RecordedRequest] = []

    def route(
        self,
        method: str,
        url: str,
        *,
        status: int = 200,
        body: bytes | str | Mapping[str, object] = b"",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        """Answers registered for one route are used in order; the last one repeats."""
        self._exact.setdefault((method, url), []).append(self._fixed(status, body, headers))

    def route_prefix(
        self,
        method: str,
        url_prefix: str,
        *,
        status: int = 200,
        body: bytes | str | Mapping[str, object] = b"",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        answer = self._fixed(status, body, headers)
        self._prefixes.setdefault((method, url_prefix), []).append(answer)

    def handler(
        self, method: str, url: str, fn: Callable[[RecordedRequest], tuple[int, bytes]]
    ) -> None:
        def answer(seen: RecordedRequest) -> tuple[int, bytes, Mapping[str, str]]:
            status, body = fn(seen)
            return status, body, {}

        self._exact.setdefault((method, url), []).append(answer)

    def unreachable(self, url_prefix: str, reason: str = "connection refused") -> None:
        self._unreachable[url_prefix] = reason

    def __call__(
        self, request: urllib.request.Request, /, *, timeout: float | None = None
    ) -> InMemoryHttpResponse:
        data = request.data
        assert data is None or isinstance(data, bytes), "the adapters send bytes"
        seen = RecordedRequest(
            request.get_method(),
            request.full_url,
            {name.lower(): value for name, value in request.header_items()},
            data,
            timeout,
        )
        self.requests.append(seen)
        for prefix, reason in self._unreachable.items():
            if seen.url.startswith(prefix):
                raise urllib.error.URLError(reason)
        status, body, headers = self._answers(seen)(seen)
        if status >= 400:
            hdrs = Message()
            for name, value in headers.items():
                hdrs[name] = value
            reason = HTTPStatus(status).phrase
            raise urllib.error.HTTPError(seen.url, status, reason, hdrs, io.BytesIO(body))
        return InMemoryHttpResponse(status, body, headers)

    def json(self, index: int) -> object:
        body = self.requests[index].body
        assert body is not None, "that request had no body"
        return json.loads(body)

    def _answers(self, seen: RecordedRequest) -> Answer:
        queue = self._exact.get((seen.method, seen.url))
        if queue is None:
            prefixes = [
                (method, prefix)
                for method, prefix in self._prefixes
                if method == seen.method and seen.url.startswith(prefix)
            ]
            if not prefixes:
                raise urllib.error.URLError(f"no route for {seen.method} {seen.url}")
            queue = self._prefixes[max(prefixes, key=lambda key: len(key[1]))]
        return queue.pop(0) if len(queue) > 1 else queue[0]

    @staticmethod
    def _fixed(
        status: int,
        body: bytes | str | Mapping[str, object],
        headers: Mapping[str, str] | None,
    ) -> Answer:
        if isinstance(body, Mapping):
            body = json.dumps(body).encode()
        raw = body.encode() if isinstance(body, str) else body
        return lambda seen: (status, raw, headers or {})


class ScriptedOllamaTransport:
    """Implements `OllamaTransportInterface`: bodies in order, the last one repeating."""

    def __init__(self, *bodies: dict[str, object]) -> None:
        self._bodies = list(bodies)
        self.calls: list[tuple[str, dict[str, object], int]] = []
        self.payloads: list[dict[str, object]] = []

    async def post_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> dict[str, object]:
        self.calls.append((url, dict(payload), timeout))
        self.payloads.append(dict(payload))
        return self._bodies.pop(0) if len(self._bodies) > 1 else self._bodies[0]
