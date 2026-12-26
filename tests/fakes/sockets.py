# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Name resolution, pinned HTTP connections and a Redis peer, with no network and no port."""

from __future__ import annotations

import asyncio
import http.client
import socket
import threading
import time
from collections.abc import Callable, Mapping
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


class InMemoryStreamConnector:
    """Implements `StreamConnectorInterface` over an `InMemoryRedis` socketpair."""

    def __init__(self, server: InMemoryRedis) -> None:
        self._server = server

    async def open(
        self, host: str, port: int, *, timeout: float
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        sock = self._server.connect(host, port, timeout)
        self._server.opened.append((host, port))
        return await asyncio.open_connection(sock=sock)


class InMemoryRedis:
    """A RESP peer on one end of a socketpair: AUTH, SELECT, GET, SET, DEL, PTTL.

    `garbage_once` answers the next connection with a line that is not RESP, `hang_up`
    closes each connection unanswered, and `refuse` is raised instead of connecting.
    `hang_up_next` and `reply_next` fault one command; a key in `wrong_type` answers GET
    with an error, as a key holding a list would. `SET ... EX` expires against `clock`.
    """

    def __init__(
        self,
        *,
        password: str | None = None,
        garbage_once: bool = False,
        hang_up: bool = False,
        refuse: OSError | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.wrong_type: set[str] = set()
        self.opened: list[tuple[str, int]] = []
        self._clock = clock
        self._expires: dict[str, float] = {}
        self._hang_up_next = False
        self._reply_next: bytes | None = None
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

    def stream_connector(self) -> InMemoryStreamConnector:
        """This peer, as the `StreamConnectorInterface` an adapter is given."""
        return InMemoryStreamConnector(self)

    def hang_up_next(self) -> None:
        """Close the connection that sends the next command, without answering it."""
        self._hang_up_next = True

    def reply_next(self, raw: bytes) -> None:
        """Answer the next command with `raw` instead; `b""` answers nothing."""
        self._reply_next = raw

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
                # Faults are claimed before the command is recorded, so a test that waits
                # for the record knows the fault has been spent.
                hang_up, self._hang_up_next = self._hang_up_next, False
                raw, self._reply_next = self._reply_next, None
                self.commands.append(parts)
                # Both faults read the command first: a peer that closed before it arrived
                # would fail the client's send, not its read.
                if self._hang_up or hang_up:
                    return
                if raw is not None:
                    stream.write(raw)
                    stream.flush()
                    continue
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
        elif command == "GET" and args[0] in self.wrong_type:
            stream.write(b"-WRONGTYPE Operation against a key holding the wrong kind of value\r\n")
        elif command == "PTTL":
            stream.write(b":%d\r\n" % self._pttl(args[0]))
        elif command == "GET":
            self._expire(args[0])
            value = self.store.get(args[0])
            if value is None:
                stream.write(b"$-1\r\n")
            else:
                encoded = value.encode()
                stream.write(b"$%d\r\n%s\r\n" % (len(encoded), encoded))
        elif command == "SET":
            self.store[args[0]] = args[1]
            self._expires.pop(args[0], None)
            if args[2:3] == ["EX"]:
                self._expires[args[0]] = self._clock() + int(args[3])
            stream.write(b"+OK\r\n")
        elif command == "INFO":
            told = b"# Server\r\nredis_version:7.2.4\r\n"
            stream.write(b"$%d\r\n%s\r\n" % (len(told), told))
        elif command == "DEL":
            stream.write(b":%d\r\n" % (self.store.pop(args[0], None) is not None))
        else:
            stream.write(b"-ERR unknown command\r\n")

    def _expire(self, key: str) -> None:
        if self._expires.get(key, float("inf")) <= self._clock():
            del self._expires[key]
            self.store.pop(key, None)

    def _pttl(self, key: str) -> int:
        self._expire(key)
        if key not in self.store:
            return -2
        if key not in self._expires:
            return -1
        return round((self._expires[key] - self._clock()) * 1000)
