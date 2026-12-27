# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import asyncio
import contextlib
import json
import threading
import urllib.parse
import urllib.request
from collections.abc import AsyncGenerator, Iterator, Mapping
from typing import Any

from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)
from vibey.infrastructure.engine.services.interfaces.urllib_ollama_transport_interface import (
    UrllibOllamaTransportInterface,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat


class UrllibOllamaTransport(UrllibOllamaTransportInterface):
    """Blocking `urllib`, kept off the event loop, and only ever over HTTP(S)."""

    def __init__(self, *, opener: UrlOpenerInterface = urllib.request.urlopen) -> None:
        # The opener is a seam, not a setting: tests hand in a double instead of
        # patching `urllib` (ADR-0016).
        self._opener = opener

    async def post_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> dict[str, object]:
        # A slow local generation must not stall the conductor's other work.
        return await asyncio.to_thread(self._send, url, payload, timeout)

    async def get_json(self, url: str, *, timeout: int) -> dict[str, object]:
        return await asyncio.to_thread(self._send, url, None, timeout)

    def _send(
        self, url: str, payload: Mapping[str, object] | None, timeout: int
    ) -> dict[str, object]:
        # `urlopen` also speaks file:, ftp: and data:. The client already refuses such a
        # base URL at construction; this is the same check at the point of use, so the
        # transport is safe on its own and not only behind that client.
        if urllib.parse.urlsplit(url).scheme not in OllamaChat._HTTP_SCHEMES:
            raise ValueError(f"refusing a non-HTTP model endpoint: {url!r}")
        request = urllib.request.Request(  # nosec B310 - scheme checked above
            url,
            data=None if payload is None else json.dumps(dict(payload)).encode(),
            headers={} if payload is None else {"Content-Type": "application/json"},
        )
        with self._opener(request, timeout=timeout) as response:
            result = json.loads(response.read())
        if not isinstance(result, dict):
            raise ValueError("Ollama returned a non-object response")
        return result

    async def stream_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> AsyncGenerator[dict[str, object], None]:
        """Each JSON line of a `stream: true` reply, as it arrives.

        The blocking read runs on a thread and hands lines to the event loop through a queue,
        so a slow generation still stalls nothing else. `timeout` bounds one read, not the
        answer: a model that keeps producing is never cut off by it.

        Stopping (the consumer was cancelled, or simply stopped reading) closes the open
        connection, which ends the blocked read at once. It used to set a flag the thread only
        looked at between lines, and wait for the thread: a model thinking silently kept a
        Ctrl+C waiting for the whole read timeout. The thread is a daemon and is not waited
        for, so nothing else keeps the process alive either."""
        loop = asyncio.get_running_loop()
        lines: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
        stop = threading.Event()
        opened: list[Any] = []

        def emit(kind: str, value: object) -> None:
            with contextlib.suppress(RuntimeError):  # the loop closed while we were stopping
                loop.call_soon_threadsafe(lines.put_nowait, (kind, value))

        def pump() -> None:
            try:
                for line in self._read_lines(url, payload, timeout, stop, opened):
                    emit("line", line)
            except Exception as exc:  # reported to the consumer, never lost on the thread
                emit("error", exc)
            else:
                emit("end", None)

        threading.Thread(target=pump, name="ollama-stream", daemon=True).start()
        try:
            while True:
                kind, value = await lines.get()
                if kind == "line":
                    yield value
                elif kind == "error":
                    raise value
                else:
                    return
        finally:
            stop.set()
            for response in opened:
                OllamaChat._abort(response)

    def _read_lines(
        self,
        url: str,
        payload: Mapping[str, object],
        timeout: int,
        stop: threading.Event,
        opened: list[Any],
    ) -> Iterator[dict[str, object]]:
        if urllib.parse.urlsplit(url).scheme not in OllamaChat._HTTP_SCHEMES:
            raise ValueError(f"refusing a non-HTTP model endpoint: {url!r}")
        request = urllib.request.Request(  # nosec B310 - scheme checked above
            url,
            data=json.dumps(dict(payload)).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self._opener(request, timeout=timeout) as response:
            opened.append(response)
            if stop.is_set():  # stopped while connecting: the abort has already come and gone
                return
            for raw in response:
                if stop.is_set():
                    return
                text = raw.strip()
                if not text:
                    continue
                line = json.loads(text)
                if not isinstance(line, dict):
                    raise ValueError("Ollama streamed a non-object line")
                yield line
