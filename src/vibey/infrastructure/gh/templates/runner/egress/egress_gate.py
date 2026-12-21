# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The runner's egress gate: the only way out of the job container (ADR-0083, 2026-10-09).

The runner container sits on a Docker network with no route out. This process sits on that
network AND the outside, and does exactly two things:

  * an HTTPS proxy (`CONNECT` only) for a declared list of hosts -- GitHub, the artifact store,
    PyPI -- on port 443, to globally routable addresses only. The name is resolved HERE and the
    address checked, so a name that points at the host, its LAN or loopback is refused whatever
    it is called.
  * a forwarder to the model server on the host that lets through four requests, and nothing
    else: the agent cannot pull, create or delete a model on the operator's machine.

Everything else -- the host's Postgres, RabbitMQ, any other loopback service, any other site --
is unreachable by construction, not by a flag the agent could ignore. Standard library only: it
runs in the stock runner image with the directory mounted read-only.
"""

from __future__ import annotations

import asyncio
import contextlib
import fnmatch
import ipaddress
import os
import socket
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

try:
    from interfaces.egress_gate_interface import (
        AccessLogInterface,
        DialerInterface,
        HostPolicyInterface,
        RequestPolicyInterface,
        ResolverInterface,
    )
except ModuleNotFoundError:  # run from outside the directory that holds `interfaces/`
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from interfaces.egress_gate_interface import (
        AccessLogInterface,
        DialerInterface,
        HostPolicyInterface,
        RequestPolicyInterface,
        ResolverInterface,
    )

MAX_HEAD = 16 * 1024
# A long prefill on a big context is silence for minutes; a hung peer is not worth a slot forever.
IDLE_SECONDS = 1800


class Destination:
    """What of a client-supplied request target may be written to the log: where it was going,
    and nothing it carried.

    A target can hold a secret in three places: credentials before an `@` (`user:token@host`),
    a query string (`?api_key=...`), and a fragment. None is needed to say where a request was
    headed, so none is kept: a host and port, or a method and a path. This is the only way
    the gate turns request text into log text, so a new listener cannot forget it.
    """

    METHOD_LIMIT = 16

    @staticmethod
    def host(target: str) -> str:
        """`host[:port]` of a `scheme://user:pw@host:port/path?query` or a `user:pw@host:port`."""
        text = target.split("://", 1)[-1]
        text = text.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        return text.rpartition("@")[2]

    @staticmethod
    def path(target: str) -> str:
        """The path of `/path?query#fragment`, without the query or the fragment."""
        return target.split("?", 1)[0].split("#", 1)[0]

    @classmethod
    def request(cls, parts: Sequence[str]) -> str:
        """`METHOD where` for a request line already split on whitespace, safe to log."""
        if not parts:
            return "(request)"
        method = parts[0][: cls.METHOD_LIMIT]
        if len(parts) < 2:
            return method
        target = parts[1]
        return f"{method} {cls.path(target) if target.startswith('/') else cls.host(target)}"


class AccessLog(AccessLogInterface):
    """One line per decision on the gate's standard output (`docker logs vibey-egress`).

    A refusal used to be a bare 403 to the job and nothing here, so a step that failed on a
    host nobody had listed gave no clue which. What is logged is the destination (a host and
    port, or a method and path, reduced by `Destination`) and the reason: never a header, a
    body, a credential or a query string. The destination is client-supplied text, so it is
    cleaned and cut before it is written.
    """

    LIMIT = 120
    # A job that makes endless connections must not make an endless log. Per kind, so a flood
    # of ALLOWs cannot hide a DENY: past RATE lines in a WINDOW the rest are counted, and one
    # line says how many when the next window opens.
    WINDOW = 60.0
    RATE = 600

    def __init__(
        self,
        out: Callable[[str], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._out = out or (lambda line: print(line, flush=True))
        self._clock = clock
        self._start = {"allow": float("-inf"), "deny": float("-inf")}
        self._count = {"allow": 0, "deny": 0}
        self._dropped = {"allow": 0, "deny": 0}

    def _say(self, kind: str, line: str) -> None:
        now = self._clock()
        if now - self._start[kind] >= self.WINDOW:
            if self._dropped[kind]:
                self._out(
                    f"egress LIMIT {self._dropped[kind]} {kind.upper()} lines were not written"
                    f" in the last {self.WINDOW:.0f}s (at most {self.RATE} a window)"
                )
            self._start[kind], self._count[kind], self._dropped[kind] = now, 0, 0
        if self._count[kind] >= self.RATE:
            self._dropped[kind] += 1
            return
        self._count[kind] += 1
        self._out(line)

    @classmethod
    def clean(cls, text: str) -> str:
        return "".join(c if c.isprintable() else "?" for c in text)[: cls.LIMIT]

    def allow(self, what: str) -> None:
        self._say("allow", f"egress ALLOW {self.clean(what)}")

    def deny(self, what: str, why: str) -> None:
        self._say("deny", f"egress DENY  {self.clean(what)} -- {why}")


class SystemResolver(ResolverInterface):
    async def resolve(self, host: str, port: int) -> Sequence[str]:
        loop = asyncio.get_running_loop()
        try:
            found = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError:
            return []
        return [str(item[4][0]) for item in found]


class TcpDialer(DialerInterface):
    async def open(
        self, address: str, port: int
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        return await asyncio.wait_for(asyncio.open_connection(address, port), timeout=30)


class HostPolicy(HostPolicyInterface):
    """Declared host patterns (`github.com`, `*.actions.githubusercontent.com`) on declared ports."""

    def __init__(self, patterns: Sequence[str], ports: Sequence[int] = (443,)) -> None:
        self._patterns = [p.strip().lower() for p in patterns if p.strip()]
        self._ports = set(ports)

    def allows(self, host: str, port: int) -> bool:
        name = host.strip().lower().rstrip(".")
        # An address literal is never a declared host: the allowlist names services, and a
        # literal would route around the resolver's check of what a name points at.
        try:
            ipaddress.ip_address(name.strip("[]"))
            return False
        except ValueError:
            pass
        return port in self._ports and any(fnmatch.fnmatchcase(name, p) for p in self._patterns)

    def public(self, address: str) -> bool:
        try:
            return ipaddress.ip_address(address).is_global
        except ValueError:
            return False


class RequestPolicy(RequestPolicyInterface):
    """The requests the agent's engine makes of the model server, and no others."""

    ALLOWED = frozenset(
        {
            ("GET", "/api/version"),
            ("GET", "/api/tags"),
            ("GET", "/v1/models"),
            ("POST", "/v1/chat/completions"),
        }
    )

    def allows(self, method: str, target: str) -> bool:
        return (method.upper(), target.split("?", 1)[0]) in self.ALLOWED


class Pipe:
    """Copies bytes one way until either end closes or goes quiet."""

    @staticmethod
    async def run(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                chunk = await asyncio.wait_for(reader.read(65536), timeout=IDLE_SECONDS)
                if not chunk:
                    break
                writer.write(chunk)
                await writer.drain()
        except (TimeoutError, OSError, asyncio.IncompleteReadError):
            pass
        finally:
            with contextlib.suppress(OSError):
                writer.close()

    @classmethod
    async def both(
        cls,
        a: tuple[asyncio.StreamReader, asyncio.StreamWriter],
        b: tuple[asyncio.StreamReader, asyncio.StreamWriter],
    ) -> None:
        await asyncio.gather(cls.run(a[0], b[1]), cls.run(b[0], a[1]))


class Head:
    """Reads one HTTP request head, bounded."""

    @staticmethod
    async def read(reader: asyncio.StreamReader) -> bytes | None:
        try:
            raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=30)
        except (TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
            return None
        return raw if len(raw) <= MAX_HEAD else None


class ConnectProxy:
    """`CONNECT host:443` for declared hosts that resolve to public addresses; 403 otherwise."""

    def __init__(
        self,
        policy: HostPolicyInterface,
        resolver: ResolverInterface | None = None,
        dialer: DialerInterface | None = None,
        log: AccessLogInterface | None = None,
    ) -> None:
        self._policy = policy
        self._resolver = resolver or SystemResolver()
        self._dialer = dialer or TcpDialer()
        self._log: AccessLogInterface = log or AccessLog()

    @staticmethod
    async def refuse(writer: asyncio.StreamWriter, status: str) -> None:
        try:
            writer.write(
                f"HTTP/1.1 {status}\r\nConnection: close\r\nContent-Length: 0\r\n\r\n".encode()
            )
            await writer.drain()
        except OSError:
            pass
        writer.close()

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await Head.read(reader)
        if head is None:
            self._log.deny("(request)", "no complete request head")
            return await self.refuse(writer, "400 Bad Request")
        parts = head.split(b"\r\n", 1)[0].decode("latin-1").split()
        if not parts or parts[0].upper() != "CONNECT":
            self._log.deny(Destination.request(parts), "only CONNECT is supported")
            return await self.refuse(writer, "405 Method Not Allowed")
        if len(parts) != 3:
            self._log.deny(Destination.request(parts), "a CONNECT request line needs a host:port")
            return await self.refuse(writer, "405 Method Not Allowed")
        host, _, port_text = parts[1].rpartition(":")
        if not port_text.isdigit():
            # The "port" is whatever the client typed: say the host, not that text.
            self._log.deny(Destination.host(host) or "(no host)", "the port is not a number")
            return await self.refuse(writer, "403 Forbidden")
        target = f"{Destination.host(host)}:{port_text}"
        if not self._policy.allows(host, int(port_text)):
            self._log.deny(target, "not on the allowlist (add the host to [runners] egress_allow)")
            return await self.refuse(writer, "403 Forbidden")
        port = int(port_text)
        everything = await self._resolver.resolve(host, port)
        addresses = [a for a in everything if self._policy.public(a)]
        # EVERY address must be public: a name that also points at the host is refused whole.
        if not everything:
            self._log.deny(target, "the name does not resolve")
            return await self.refuse(writer, "403 Forbidden")
        if len(addresses) != len(everything):
            self._log.deny(target, "resolves to an address that is not public")
            return await self.refuse(writer, "403 Forbidden")
        try:
            upstream = await self._dialer.open(addresses[0], port)
        except (OSError, TimeoutError):
            self._log.deny(target, "the upstream did not accept the connection")
            return await self.refuse(writer, "502 Bad Gateway")
        self._log.allow(target)
        writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        await writer.drain()
        await Pipe.both((reader, writer), upstream)


class ModelGate:
    """Forwards the allowed requests to the model server on the host, one request a connection."""

    def __init__(
        self,
        upstream: tuple[str, int],
        policy: RequestPolicyInterface | None = None,
        dialer: DialerInterface | None = None,
        log: AccessLogInterface | None = None,
    ) -> None:
        self._upstream = upstream
        self._policy = policy or RequestPolicy()
        self._dialer = dialer or TcpDialer()
        self._log: AccessLogInterface = log or AccessLog()

    @staticmethod
    def one_request(head: bytes) -> bytes:
        """The head with `Connection: close` and without the headers that would keep the
        connection open or hand the upstream a second request, so the gate has judged the only
        request the connection will ever carry."""
        lines = head.split(b"\r\n")
        keep = [
            line
            for line in lines[1:-2]
            if line.split(b":", 1)[0].strip().lower()
            not in {b"connection", b"proxy-connection", b"keep-alive", b"upgrade", b"te"}
        ]
        return b"\r\n".join([lines[0], *keep, b"Connection: close", b"", b""])

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await Head.read(reader)
        if head is None:
            self._log.deny("(model request)", "no complete request head")
            return await ConnectProxy.refuse(writer, "400 Bad Request")
        line = head.split(b"\r\n", 1)[0].decode("latin-1").split()
        if len(line) != 3 or not self._policy.allows(line[0], line[1]):
            self._log.deny(
                Destination.request(line) if line else "(model request)",
                "not one of the model requests allowed",
            )
            return await ConnectProxy.refuse(writer, "403 Forbidden")
        try:
            upstream = await self._dialer.open(*self._upstream)
        except (OSError, TimeoutError):
            self._log.deny(Destination.request(line), "the host's model server did not answer")
            return await ConnectProxy.refuse(writer, "502 Bad Gateway")
        self._log.allow(Destination.request(line))
        upstream[1].write(self.one_request(head))
        await upstream[1].drain()
        await Pipe.both((reader, writer), upstream)


class Gate:
    """Both listeners, from the environment the supervisor sets."""

    def __init__(self, env: dict[str, str]) -> None:
        self._env = env

    async def serve(self) -> None:
        patterns = self._env.get("EGRESS_ALLOW", "").split(",")
        host, _, port = self._env.get(
            "EGRESS_MODEL_UPSTREAM", "host.docker.internal:11434"
        ).rpartition(":")
        proxy = ConnectProxy(HostPolicy(patterns))
        servers = [
            await asyncio.start_server(
                proxy.handle,
                "0.0.0.0",
                int(self._env.get("EGRESS_PROXY_PORT", "3128")),  # nosec B104 - inside the gate container only
            )
        ]
        # `EGRESS_MODEL_GATE=off` leaves the model server unreachable: a job that only needs
        # the allow-listed hosts (a container job, `[isolation] egress`) must not also be handed
        # the operator's model on the host. Anything else, or unset, keeps the runner's gate.
        model_line = "off"
        if self._env.get("EGRESS_MODEL_GATE", "on").lower() != "off":
            model = ModelGate((host, int(port)))
            servers.append(
                await asyncio.start_server(
                    model.handle,
                    "0.0.0.0",
                    int(self._env.get("EGRESS_MODEL_PORT", "11434")),  # nosec B104 - inside the gate container only
                )
            )
            model_line = f"{host}:{port}"
        print(f"egress gate up: allow={patterns} model={model_line}", flush=True)
        await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    asyncio.run(Gate(dict(os.environ)).serve())
