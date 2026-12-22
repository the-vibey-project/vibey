# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Name resolution, pinned HTTP connections and a Redis peer, with no network and no port."""

from __future__ import annotations

import http.client
import socket
import threading
from collections.abc import Mapping
from typing import Any, BinaryIO


class StaticResolver:
    """Implements `AddressResolverInterface` from a table of host to addresses."""

    def __init__(
        self,
        answers: Mapping[str, list[str]] | None = None,
        *,
        fail: BaseException | None = None,
    ) -> None:
        self._answers = dict(answers or {})
        self._fail = fail
        self.queries: list[tuple[str, int]] = []

    def getaddrinfo(self, host: str, port: int, *, type: int) -> list[tuple[Any, ...]]:
        self.queries.append((host, port))
        if self._fail is not None:
            raise self._fail
        if host not in self._answers:
            raise socket.gaierror(f"unknown host {host}")
        return [(socket.AF_INET, type, 6, "", (ip, port)) for ip in self._answers[host]]


class InMemoryHttpReply:
    def __init__(self, status: int) -> None:
        self.status = status

    def read(self) -> bytes:
        return b""


class InMemoryHttpConnection(http.client.HTTPConnection):
    """An `HTTPConnection` that records the request and opens nothing."""

    def __init__(self, host: str, port: int, status: int, log: list[tuple[Any, ...]]) -> None:
        super().__init__(host, port)
        self._status = status
        self._log = log
        self.closed = False

    def request(
        self,
        method: str,
        url: str,
        body: Any = None,
        headers: Mapping[str, Any] | None = None,
        *,
        encode_chunked: bool = False,
    ) -> None:
        self._log.append((method, url, body, dict(headers or {})))

    def getresponse(self) -> Any:
        return InMemoryHttpReply(self._status)

    def close(self) -> None:
        self.closed = True


class InMemoryPinnedConnections:
    """Implements `PinnedConnectionFactoryInterface` and keeps every pin it was asked for."""

    def __init__(self, status: int = 200, fail: BaseException | None = None) -> None:
        self._status = status
        self._fail = fail
        self.pins: list[tuple[str, str, int, str]] = []
        self.requests: list[tuple[Any, ...]] = []
        self.made: list[InMemoryHttpConnection] = []

    def connection(
        self, scheme: str, host: str, port: int, ip: str, timeout: float
    ) -> InMemoryHttpConnection:
        self.pins.append((scheme, host, port, ip))
        if self._fail is not None:
            raise self._fail
        made = InMemoryHttpConnection(host, port, self._status, self.requests)
        self.made.append(made)
        return made


class InMemoryRedis:
    """A RESP peer on one end of a socketpair: AUTH, SELECT, GET, SET, DEL.

    `garbage_once` answers the next connection with a line that is not RESP, `hang_up`
    closes each connection unanswered, and `refuse` is raised instead of connecting.
    """

    def __init__(
        self,
        *,
        password: str | None = None,
        garbage_once: bool = False,
        hang_up: bool = False,
        refuse: OSError | None = None,
    ) -> None:
        self.store: dict[str, str] = {}
        self.commands: list[list[str]] = []
        self.dialled: list[tuple[str, int, float]] = []
        self.selected_db = 0
        self._password = password
        self._garbage_once = garbage_once
        self._hang_up = hang_up
        self._refuse = refuse

    def connector(self) -> InMemoryRedis:
        """This peer, as the `SocketConnectorInterface` an adapter is given."""
        return self

    def connect(self, host: str, port: int, timeout: float) -> socket.socket:
        self.dialled.append((host, port, timeout))
        if self._refuse is not None:
            raise self._refuse
        ours, theirs = socket.socketpair()
        ours.settimeout(timeout)
        threading.Thread(target=self._serve, args=(theirs,), daemon=True).start()
        return ours

    def _serve(self, peer: socket.socket) -> None:
        with peer, peer.makefile("rwb") as stream:
            authed = self._password is None
            while line := stream.readline():
                parts = []
                for _ in range(int(line[1:])):
                    length = int(stream.readline()[1:])
                    parts.append(stream.read(length).decode())
                    stream.read(2)
                self.commands.append(parts)
                # Both faults read the command first: a peer that closed before it arrived
                # would fail the client's send, not its read.
                if self._hang_up:
                    return
                if self._garbage_once:
                    self._garbage_once = False
                    stream.write(b"not a resp reply\n")
                    return
                if parts[0].upper() == "AUTH":
                    authed = parts[1:] == [self._password]
                    stream.write(b"+OK\r\n" if authed else b"-ERR invalid password\r\n")
                elif not authed:
                    stream.write(b"-ERR authentication required\r\n")
                else:
                    self._reply(stream, parts)
                stream.flush()

    def _reply(self, stream: BinaryIO, parts: list[str]) -> None:
        command, args = parts[0].upper(), parts[1:]
        if command == "SELECT":
            self.selected_db = int(args[0])
            stream.write(b"+OK\r\n")
        elif command == "GET":
            value = self.store.get(args[0])
            if value is None:
                stream.write(b"$-1\r\n")
            else:
                encoded = value.encode()
                stream.write(b"$%d\r\n%s\r\n" % (len(encoded), encoded))
        elif command == "SET":
            self.store[args[0]] = args[1]
            stream.write(b"+OK\r\n")
        elif command == "DEL":
            stream.write(b":%d\r\n" % (self.store.pop(args[0], None) is not None))
        else:
            stream.write(b"-ERR unknown command\r\n")
