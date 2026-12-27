# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

from anyio import EndOfStream
from anyio.abc import ByteReceiveStream

from vibey.infrastructure.codexloop.services.client import Client
from vibey.infrastructure.codexloop.services.interfaces.line_reader_interface import (
    LineReaderInterface,
)


class _LineReader(LineReaderInterface):
    def __init__(
        self, stream: ByteReceiveStream, *, max_line_bytes: int = Client._MAX_LINE_BYTES
    ) -> None:
        self._stream = stream
        self._max_line_bytes = max_line_bytes
        self._buf = bytearray()
        self._eof = False

    async def read_matching(self, request_id: int) -> dict[str, Any] | None:
        while True:
            line = await self._readline()
            if line is None:
                return None
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                return None
            if not isinstance(obj, dict):  # pragma: no cover
                return None
            if obj.get("id") == request_id:
                return obj

    async def _readline(self) -> str | None:
        while True:
            nl = self._buf.find(b"\n")
            if nl != -1:
                raw = bytes(self._buf[:nl])
                del self._buf[: nl + 1]
                if len(raw) > self._max_line_bytes:  # pragma: no cover
                    return None
                return raw.decode("utf-8", errors="replace")
            if self._eof:
                if not self._buf:  # pragma: no branch — trailing buffer rare
                    return None
                raw = bytes(self._buf)  # pragma: no cover
                self._buf.clear()  # pragma: no cover
                if len(raw) > self._max_line_bytes:  # pragma: no cover
                    return None
                return raw.decode("utf-8", errors="replace")  # pragma: no cover
            try:
                chunk = await self._stream.receive(Client._RECEIVE_CHUNK)
            except EndOfStream:
                self._eof = True
                continue
            if not chunk:  # pragma: no cover
                self._eof = True
                continue
            self._buf.extend(chunk)
