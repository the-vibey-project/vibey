# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

from anyio import EndOfStream
from anyio.abc import ByteReceiveStream

from vibey.infrastructure.codexloop.services.interfaces.appserver_line_reader_interface import (
    AppserverLineReaderInterface,
)


class Appserver_LineReader(AppserverLineReaderInterface):
    def __init__(self, stream: ByteReceiveStream) -> None:
        self._stream = stream
        self._buf = bytearray()

    async def read_line(self) -> dict[str, Any] | None:
        from vibey.infrastructure.codexloop.services.codexloop_gateway import CodexloopGateway

        while True:
            newline = self._buf.find(b"\n")
            if newline >= 0:
                raw = bytes(self._buf[:newline])
                del self._buf[: newline + 1]
                if not raw.strip():
                    continue
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):  # pragma: no cover
                    continue
                return data if isinstance(data, dict) else None
            if (
                len(self._buf) > CodexloopGateway._MAX_LINE_BYTES
            ):  # pragma: no cover — pathological line
                self._buf.clear()
                return None
            try:
                chunk = await self._stream.receive(CodexloopGateway._RECEIVE_CHUNK)
            except EndOfStream:
                return None
            if not chunk:  # pragma: no cover
                return None
            self._buf.extend(chunk)
