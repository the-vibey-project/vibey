# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The resolver, pinned-connection and Redis fakes behind the socket seams (#417)."""

import http.client
import socket

import pytest

from tests.fakes.sockets import InMemoryPinnedConnections, InMemoryRedis, StaticResolver
from vibey.infrastructure.engine.services.address_resolver import AddressResolver
from vibey.infrastructure.engine.services.interfaces.address_resolver_interface import (
    AddressResolverInterface,
)
from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
    SocketConnectorInterface,
)
from vibey.infrastructure.engine.services.pinned_connection_factory import PinnedConnectionFactory
from vibey.infrastructure.engine.services.socket_connector import SocketConnector


def _send(sock: socket.socket, *parts: str) -> bytes:
    frame = f"*{len(parts)}\r\n" + "".join(f"${len(p)}\r\n{p}\r\n" for p in parts)
    sock.sendall(frame.encode())
    return sock.recv(4096)


def test_static_resolver_answers_records_and_fails_on_cue() -> None:
    resolver = StaticResolver({"a.test": ["93.184.216.34"]})

    (entry,) = resolver.getaddrinfo("a.test", 80, type=socket.SOCK_STREAM)

    assert entry[4] == ("93.184.216.34", 80)
    with pytest.raises(socket.gaierror):
        resolver.getaddrinfo("b.test", 80, type=socket.SOCK_STREAM)
    assert resolver.queries == [("a.test", 80), ("b.test", 80)]
    with pytest.raises(OSError, match="down"):
        StaticResolver(fail=OSError("down")).getaddrinfo("a.test", 80, type=socket.SOCK_STREAM)


def test_pinned_connections_record_the_pin_and_the_request() -> None:
    connections = InMemoryPinnedConnections(status=204)

    connection = connections.connection("https", "a.test", 443, "93.184.216.34", 3)
    connection.request("POST", "/h", body=b"b", headers={"K": "v"})

    assert connection.getresponse().status == 204
    assert connections.pins == [("https", "a.test", 443, "93.184.216.34")]
    assert connections.requests == [("POST", "/h", b"b", {"K": "v"})]
    with pytest.raises(OSError, match="refused"):
        InMemoryPinnedConnections(fail=OSError("refused")).connection(
            "http", "a.test", 80, "93.184.216.34", 3
        )


def test_in_memory_redis_serves_get_set_del_over_a_socketpair() -> None:
    redis = InMemoryRedis()

    with redis.connector().connect("cache", 6379, 2) as sock:
        assert _send(sock, "SET", "k", "v", "EX", "60") == b"+OK\r\n"
        assert _send(sock, "GET", "k") == b"$1\r\nv\r\n"
        assert _send(sock, "DEL", "k") == b":1\r\n"
        assert _send(sock, "GET", "k") == b"$-1\r\n"
        assert _send(sock, "PING").startswith(b"-ERR unknown")

    assert redis.commands[0] == ["SET", "k", "v", "EX", "60"]


def test_in_memory_redis_auth_and_select() -> None:
    redis = InMemoryRedis(password="pw")

    with redis.connector().connect("cache", 6379, 2) as sock:
        assert _send(sock, "GET", "k").startswith(b"-ERR authentication")
        assert _send(sock, "AUTH", "no").startswith(b"-ERR invalid")
        assert _send(sock, "AUTH", "pw") == b"+OK\r\n"
        assert _send(sock, "SELECT", "3") == b"+OK\r\n"

    assert redis.selected_db == 3


def test_system_resolver_and_tcp_connector_satisfy_their_seams() -> None:
    assert isinstance(AddressResolver(), AddressResolverInterface)
    assert isinstance(SocketConnector(), SocketConnectorInterface)


def test_the_pinned_factory_dials_the_address_and_names_the_host() -> None:
    plain = PinnedConnectionFactory().connection("http", "a.test", 80, "93.184.216.34", 1)
    secure = PinnedConnectionFactory().connection("https", "a.test", 443, "93.184.216.34", 1)

    assert (plain.host, secure.host) == ("a.test", "a.test")
    assert isinstance(secure, http.client.HTTPSConnection)


def test_the_tcp_connector_reaches_a_listener() -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]

        with SocketConnector().connect("127.0.0.1", port, 2) as client:
            assert client.getpeername() == ("127.0.0.1", port)
