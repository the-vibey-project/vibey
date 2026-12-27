# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey acp`'s stdio: stdout carries ACP frames and nothing else (SP-ACP, review focus 1).

The ACP transport says the agent must not write anything to stdout that is not a valid ACP
message. vibey reuses code that prints (doctor checks, `typer.echo`) and starts children that
inherit fd 1, so policing writers cannot hold that line. `guard` moves the line instead: it
keeps a private duplicate of the real stdout for protocol frames, then points fd 1 itself at
stderr, so a stray `print`, a `typer.echo` and an inheriting child all land on stderr.

stdin is guarded the same way (SP-ACP Task 11a): the protocol's input is read through a private,
non-inheritable duplicate, and fd 0 itself is pointed at `/dev/null`. A child a doctor section
starts (a service-manager query, the Sabbath location lookup) or anything else in the process
that reads stdin then reads nothing, and can never take a byte of the client's messages.

Frames are written with `os.write` in a worker thread until every byte is out. A frame whose
write is cancelled is still written whole before the cancel propagates: half a line would
corrupt the stream, and the peer's write lock is released as soon as the cancel is raised.
Declared by `interfaces/stdio_transport_interface.py`.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import select
import stat
import sys
import threading
from collections.abc import Callable
from typing import Final

from vibey.infrastructure.engine.services.interfaces.stdio_transport_interface import (
    StdioTransportInterface,
)


class StdioTransport(StdioTransportInterface):
    """Declared by `interfaces/stdio_transport_interface.py::StdioTransportInterface`."""

    READ_CHUNK_BYTES: Final = 65_536

    """How much the thread reader asks for at a time when stdin is not a pipe."""

    def __init__(
        self,
        *,
        stdin_fd: int = 0,
        stdout_fd: int = 1,
        stderr_fd: int = 2,
        dup: Callable[[int], int] = os.dup,
        open_null: Callable[[], int] = lambda: os.open(os.devnull, os.O_RDONLY),
    ) -> None:
        """`dup` and `open_null` are how `guard` duplicates a descriptor and opens /dev/null:
        seams, so a test stands in for a closed stdin without patching `os` for the whole
        process (SP-ACP Task 11b, review 1 N-7)."""
        self._dup = dup
        self._open_null = open_null
        self._stdin_fd = stdin_fd
        self._stdout_fd = stdout_fd
        self._stderr_fd = stderr_fd
        self._private_fd: int | None = None
        self._input_fd = stdin_fd
        """Where the protocol's input is read: stdin itself, or its private duplicate after
        `guard`."""

    def guard(self) -> int:
        # stdin first: were it closed, its number would be the lowest free one, and the stdout
        # duplicate below would take it -- and be read as the protocol's input.
        self._guard_stdin()
        private = self._dup(self._stdout_fd)  # not inheritable: a child never sees the protocol
        os.dup2(self._stderr_fd, self._stdout_fd)
        sys.stdout = sys.stderr
        self._private_fd = private
        return private

    def _guard_stdin(self) -> None:
        # Not inheritable either: only this process reads the client's messages. A closed stdin
        # has nothing to keep, and its number becomes /dev/null below.
        with contextlib.suppress(OSError):
            self._input_fd = self._dup(self._stdin_fd)
        null = self._open_null()
        if null != self._stdin_fd:  # a closed stdin's number is the lowest free one: kept open
            os.dup2(null, self._stdin_fd)
            os.close(null)

    async def reader(self, limit: int) -> asyncio.StreamReader:
        loop = asyncio.get_running_loop()
        reader = asyncio.StreamReader(limit=limit, loop=loop)
        if self._is_stream():
            pipe = os.fdopen(self._input_fd, "rb", buffering=0, closefd=False)
            await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), pipe)
        else:
            # A regular file, a tty, /dev/null, anything the loop cannot watch: read it in a daemon
            # thread, so a read that never returns cannot hold the interpreter open at exit.
            threading.Thread(
                target=self._pump, args=(loop, reader), name="vibey-acp-stdin", daemon=True
            ).start()
        return reader

    async def write_line(self, line: str) -> None:
        pending = asyncio.ensure_future(self._write_all(line.encode("utf-8")))
        interrupted = False
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                interrupted = True
        if interrupted:
            pending.exception()  # read, so a failed write is not logged as never retrieved
            raise asyncio.CancelledError
        pending.result()

    async def _write_all(self, data: bytes) -> None:
        fd = self._private_fd if self._private_fd is not None else self._stdout_fd
        view = memoryview(data)
        while view:
            written = await asyncio.to_thread(self._write_some, fd, view)
            view = view[written:]

    @staticmethod
    def _write_some(fd: int, data: memoryview) -> int:
        """`os.write`, waiting for room when the fd is non-blocking and full.

        `connect_read_pipe` makes stdin's open file description non-blocking, and a client that
        gives one socket or tty for both stdin and stdout shares it with this fd; a write that
        stopped at EAGAIN would otherwise leave half a frame on the wire.
        """
        while True:
            try:
                return os.write(fd, data)
            except BlockingIOError:
                select.select([], [fd], [])

    def _is_stream(self) -> bool:
        """Whether stdin is a pipe or a socket, the only kinds the event loop is given.

        A character device is not: `/dev/null` cannot be polled at all (kqueue says EINVAL),
        so the loop would never see its EOF. It, a tty and a regular file use the thread reader.
        """
        try:
            mode = os.fstat(self._input_fd).st_mode
        except OSError:
            return False
        return stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode)

    def _pump(self, loop: asyncio.AbstractEventLoop, reader: asyncio.StreamReader) -> None:
        while True:
            try:
                chunk = os.read(self._input_fd, StdioTransport.READ_CHUNK_BYTES)
            except OSError:
                chunk = b""  # an unreadable stdin ends the stream instead of hanging it
            if not chunk:
                loop.call_soon_threadsafe(reader.feed_eof)
                return
            loop.call_soon_threadsafe(reader.feed_data, chunk)
