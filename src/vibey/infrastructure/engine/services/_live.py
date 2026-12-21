# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import contextlib
import socket
import threading
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.engine.models._cancelled import _Cancelled
from vibey.infrastructure.engine.services.interfaces.live_interface import LiveInterface


class _Live(LiveInterface):
    """What the fetch's thread holds, shared with the caller under one lock: its connection, the
    hosts it has reached, the one deadline every step is measured against, and whether the caller
    has given up (`cancel`). Once cancelled, nothing more is resolved, connected, sent or read: a
    connection made after the cancel is closed the moment it is handed over."""

    def __init__(
        self, deadline: float, clock: Callable[[], float], hosts: list[str] | None = None
    ) -> None:
        self.hosts: list[str] = hosts if hosts is not None else []
        """The caller's own list when it gave one, so what was reached outlives any failure."""
        self._deadline = deadline
        self._clock = clock
        self._lock = threading.Lock()
        self._cancelled = False
        self._connection: Any = None

    def cancel(self) -> None:
        """Give up: mark the fetch cancelled and shut the live socket, so a read blocked on it
        returns at once."""
        with self._lock:
            self._cancelled = True
            connection, self._connection = self._connection, None
        if connection is not None:
            self._shut(connection)

    def check(self) -> float:
        """The seconds left before the deadline; raises when the caller gave up or none are."""
        with self._lock:
            if self._cancelled:
                raise _Cancelled
        left = self._deadline - self._clock()
        if left <= 0:
            raise _Cancelled
        return left

    def adopt(self, connection: Any) -> Any:
        """`connection`, held as the live one; or, when the caller gave up while it was being
        made, closed at once, and the fetch stops."""
        with self._lock:
            if not self._cancelled:
                self._connection = connection
                return connection
        self._shut(connection)
        raise _Cancelled

    def bound(self, connection: Any) -> None:
        """Bound the next blocking step on `connection`'s socket by the time left in all."""
        left = self.check()
        connection.timeout = left
        sock = getattr(connection, "sock", None)
        if sock is not None:
            sock.settimeout(left)

    @staticmethod
    def _shut(connection: Any) -> None:
        sock = getattr(connection, "sock", None)
        if sock is not None:
            # Already gone is fine: the close below is all that is left to do.
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
        connection.close()
