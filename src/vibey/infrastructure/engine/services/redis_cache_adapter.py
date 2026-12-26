# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from typing import Any

from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.infrastructure.engine.models.redis_error import RedisError
from vibey.infrastructure.engine.services._resp_reader import _RespReader
from vibey.infrastructure.engine.services.interfaces.redis_cache_adapter_interface import (
    RedisCacheAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
    SocketConnectorInterface,
)
from vibey.infrastructure.engine.services.redis import Redis
from vibey.infrastructure.engine.services.redis_url_parser import RedisUrlParser
from vibey.infrastructure.engine.services.socket_connector import SocketConnector


class RedisCacheAdapter(RedisCacheAdapterInterface, CachePortInterface):
    def __init__(
        self, *, url: str, timeout: int = 5, connector: SocketConnectorInterface | None = None
    ) -> None:
        self._connector = connector or SocketConnector()
        parsed = RedisUrlParser().parse(url)
        self._host = parsed.host
        self._port = parsed.port
        self._password = parsed.password
        self._db = parsed.db
        self._timeout = timeout

    def _roundtrip(self, *parts: bytes) -> Any:
        try:
            with self._connector.connect(self._host, self._port, self._timeout) as sock:
                sock.settimeout(self._timeout)
                reader = _RespReader(sock)
                if self._password is not None:
                    sock.sendall(Redis._encode(b"AUTH", self._password.encode()))
                    reader.read()
                if self._db:
                    sock.sendall(Redis._encode(b"SELECT", str(self._db).encode()))
                    reader.read()
                sock.sendall(Redis._encode(*parts))
                return reader.read()
        except OSError as exc:
            raise RedisError(f"redis roundtrip failed: {exc}") from exc

    async def get(self, key: str) -> str | None:
        result = await asyncio.to_thread(self._roundtrip, b"GET", key.encode())
        return None if result is None else str(result)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        parts: tuple[bytes, ...] = (b"SET", key.encode(), value.encode())
        if ttl_seconds is not None:
            parts += (b"EX", str(ttl_seconds).encode())
        await asyncio.to_thread(self._roundtrip, *parts)

    async def server_version(self) -> str:
        told = str(await asyncio.to_thread(self._roundtrip, b"INFO", b"server"))
        fields = dict(line.split(":", 1) for line in told.splitlines() if ":" in line)
        # Valkey reports a compatibility `redis_version` as well, so its own comes first.
        return fields.get("valkey_version") or fields.get("redis_version") or "unknown"

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._roundtrip, b"DEL", key.encode())
