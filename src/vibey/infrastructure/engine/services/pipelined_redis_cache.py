# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One persistent asyncio connection to Valkey, authenticated once and pipelined.

RESP carries no request ids, so replies are matched to commands by order alone. Any
exchange that stops early (a socket fault, a timeout, a cancelled caller) therefore
drops the connection: reusing it would hand the next caller another key's reply.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Sequence

from vibey.infrastructure.engine.models.redis_error import RedisError
from vibey.infrastructure.engine.services.interfaces.pipelined_redis_cache_interface import (
    PipelinedRedisCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.stream_connector_interface import (
    StreamConnectorInterface,
)
from vibey.infrastructure.engine.services.redis import Redis
from vibey.infrastructure.engine.services.redis_url_parser import RedisUrlParser
from vibey.infrastructure.engine.services.stream_connector import StreamConnector


class PipelinedRedisCache(PipelinedRedisCacheInterface):
    def __init__(
        self,
        *,
        url: str,
        timeout: float = 5.0,
        connector: StreamConnectorInterface | None = None,
    ) -> None:
        self._url = RedisUrlParser().parse(url)
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._timeout = timeout
        self._connector = connector or StreamConnector()
        self._lock: asyncio.Lock | None = None
        self._streams: tuple[asyncio.StreamReader, asyncio.StreamWriter] | None = None

    async def get(self, key: str) -> str | None:
        (value,) = await self._pipeline([(b"GET", key.encode())])
        return None if value is None else str(value)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        command: tuple[bytes, ...] = (b"SET", key.encode(), value.encode())
        if ttl_seconds is not None:
            command += (b"EX", str(ttl_seconds).encode())
        await self._pipeline([command])

    async def delete(self, key: str) -> None:
        await self._pipeline([(b"DEL", key.encode())])

    async def get_many_with_ttl(self, keys: Sequence[str]) -> list[tuple[str | None, int]]:
        if not keys:
            return []
        replies = await self._pipeline(
            [(verb, key.encode()) for key in keys for verb in (b"GET", b"PTTL")]
        )
        return [
            (None if value is None else str(value), int(str(ttl)))
            for value, ttl in zip(replies[::2], replies[1::2], strict=True)
        ]

    async def close(self) -> None:
        async with self._guard():
            if self._streams is None:
                return
            _reader, writer = self._streams
            self._streams = None
            writer.close()
            # A peer that is already gone is the state close() asks for.
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    def _guard(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def _pipeline(self, commands: Sequence[tuple[bytes, ...]]) -> list[object]:
        async with self._guard():
            try:
                streams = self._streams or await self._open()
                replies = await self._exchange(streams, commands)
            except (OSError, EOFError, ValueError, asyncio.LimitOverrunError) as exc:
                self._drop()
                raise RedisError(f"redis pipeline failed: {exc}") from exc
            except BaseException:
                self._drop()
                raise
        for reply in replies:
            if isinstance(reply, RedisError):
                raise reply
        return replies

    async def _open(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        # Kept before the handshake, so a failed one is dropped like any other fault.
        streams = self._streams = await self._connector.open(
            self._url.host, self._url.port, timeout=self._timeout
        )
        handshake: list[tuple[bytes, ...]] = []
        if self._url.password is not None:
            handshake.append((b"AUTH", self._url.password.encode()))
        if self._url.db:
            handshake.append((b"SELECT", str(self._url.db).encode()))
        if handshake:
            for reply in await self._exchange(streams, handshake):
                if isinstance(reply, RedisError):
                    # A connection that failed its handshake is not one to keep.
                    raise reply
        return streams

    async def _exchange(
        self,
        streams: tuple[asyncio.StreamReader, asyncio.StreamWriter],
        commands: Sequence[tuple[bytes, ...]],
    ) -> list[object]:
        reader, writer = streams

        async def round_trip() -> list[object]:
            writer.write(b"".join(Redis._encode(*command) for command in commands))
            await writer.drain()
            return [await self._read_reply(reader) for _ in commands]

        return await asyncio.wait_for(round_trip(), self._timeout)

    async def _read_reply(self, reader: asyncio.StreamReader) -> object:
        line = (await reader.readuntil(b"\r\n"))[:-2].decode()
        kind, rest = line[:1], line[1:]
        if kind == "+":
            return rest
        if kind == "-":
            # Returned, not raised: the replies behind it are still on the stream.
            return RedisError(f"redis error: {rest}")
        if kind == ":":
            return int(rest)
        if kind == "$":
            length = int(rest)
            if length < 0:
                return None
            return (await reader.readexactly(length + 2))[:-2].decode()
        raise ValueError(f"unexpected redis reply: {line!r}")

    def _drop(self) -> None:
        if self._streams is None:
            return
        _reader, writer = self._streams
        self._streams = None
        # abort, not close: close would wait to flush to a server that may never read.
        writer.transport.abort()
