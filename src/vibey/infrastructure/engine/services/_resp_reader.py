# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import socket
from typing import Any

from vibey.infrastructure.engine.models.redis_error import RedisError
from vibey.infrastructure.engine.services.interfaces.resp_reader_interface import (
    RespReaderInterface,
)


class _RespReader(RespReaderInterface):
    def __init__(self, sock: socket.socket) -> None:
        self._file = sock.makefile("rb")

    def read(self) -> Any:
        line = self._file.readline().decode("utf-8")
        if not line:
            raise RedisError("redis closed the connection")
        kind, rest = line[0], line[1:].rstrip("\r\n")
        if kind == "+":
            return rest
        if kind == "-":
            raise RedisError(f"redis error: {rest}")
        if kind == ":":
            return int(rest)
        if kind == "$":
            length = int(rest)
            if length < 0:
                return None
            data = self._file.read(length)
            self._file.read(2)
            return data.decode("utf-8")
        raise RedisError(f"unexpected redis reply: {line!r}")
