# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import atexit
import contextlib
import logging
import threading
from collections import deque

from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.buffered_shipper_interface import (
    BufferedShipperInterface,
)


class _BufferedShipper(logging.Handler, BufferedShipperInterface):
    """Internal base — buffer + flush-thread + batching + atexit + counters.

    Parameters
    ----------
    counter_prefix:
        The dot-separated prefix for ``bump_counter`` keys, e.g. ``"panther"``.
        The base class bumps ``{prefix}.transport.{dropped,error,ok,records}``;
        subclasses may bump additional keys (e.g. ``throttled``, ``posts``).
    batch_size:
        Flush when the buffer contains this many records.  The background thread
        also flushes on ``flush_interval`` regardless.
    max_batch_bytes:
        If set (> 0), a single ``_ship`` call never exceeds this many encoded
        bytes.  The batch is split and ``_ship`` is called multiple times per
        drain cycle.  ``None`` disables byte-aware splitting.
    flush_interval:
        Seconds between background flushes.  The thread also wakes immediately
        when ``batch_size`` is reached.
    max_buffer:
        Maximum number of records held in memory.  When the buffer is full,
        the oldest record is silently evicted (``deque(maxlen=…)`` semantics)
        and the dropped counter is incremented.
    drain_wait:
        Longest a drain waits for another drain to finish shipping before it
        gives up, leaving its records buffered.  ``None`` means
        ``max(flush_interval, 2.0) + 1.0``, the bound ``close()`` also gives the
        flush thread to exit.

    One drain ships at a time, so batches reach the sink in the order their
    records were emitted and ``_ship`` is never called concurrently.
    """

    # Subclasses may override the thread name for easier debugging.
    _THREAD_NAME: str = "buffered-shipper"

    def __init__(
        self,
        *,
        counter_prefix: str,
        batch_size: int = 100,
        max_batch_bytes: int | None = None,
        flush_interval: float = 5.0,
        max_buffer: int = 10_000,
        drain_wait: float | None = None,
    ) -> None:
        super().__init__()

        self._counter_prefix = counter_prefix
        self._batch_size = max(1, batch_size)
        self._max_batch_bytes: int | None = (
            max(1, max_batch_bytes) if max_batch_bytes and max_batch_bytes > 0 else None
        )
        self._flush_interval = max(0.1, flush_interval)
        self._drain_wait = (
            max(self._flush_interval, 2.0) + 1.0 if drain_wait is None else max(0.0, drain_wait)
        )

        max_buffer = max(1, max_buffer)
        self._buffer: deque[str] = deque(maxlen=max_buffer)
        self._lock = threading.Lock()
        # Held from taking a batch until it has shipped. Reentrant, so a `_ship`
        # that flushes its own handler does not wait on itself.
        self._drain_lock = threading.RLock()

        self._flush_now = threading.Event()
        self._stop_event = threading.Event()
        self._closed = False
        self._close_lock = threading.Lock()

        self._flush_thread = threading.Thread(
            target=self._flush_loop,
            name=self._THREAD_NAME,
            daemon=True,
        )
        self._flush_thread.start()

        self._atexit_ref = self.close
        atexit.register(self._atexit_ref)

    # ------------------------------------------------------------------
    # logging.Handler API
    # ------------------------------------------------------------------

    def emit(self, record: logging.LogRecord) -> None:
        """Format *record* and append it to the in-memory buffer.

        Never raises.  If the buffer is full the oldest record is evicted by
        the underlying ``deque``; the drop is counted.  If the buffer reaches
        ``batch_size`` after the append, the background thread is signalled to
        flush immediately.
        """
        try:
            line = self.format(record)
            maxlen = self._buffer.maxlen or 0
            with self._lock:
                was_full = maxlen > 0 and len(self._buffer) >= maxlen
                self._buffer.append(line)
                current_size = len(self._buffer)
            if was_full:
                Counters.bump_counter(f"{self._counter_prefix}.transport.dropped")
            if current_size >= self._batch_size:
                self._flush_now.set()
        except Exception:
            self.handleError(record)

    def flush(self) -> None:
        """Synchronously drain and ship everything currently in the buffer.

        Blocking — intended for explicit flush calls (e.g. test helpers or the
        ``close()`` path).  Safe to call from any thread.  Never raises.
        """
        with contextlib.suppress(Exception):
            self._drain_and_ship()

    def close(self) -> None:
        """Stop the background thread, drain remaining records, and clean up.

        Idempotent — safe to call multiple times (e.g. both explicitly and via
        ``atexit``).  Blocks until the flush thread exits or a timeout elapses.
        """
        with self._close_lock:
            if self._closed:
                return
            self._closed = True

        try:
            self._stop_event.set()
            self._flush_now.set()
            if (
                self._flush_thread.is_alive()
                and self._flush_thread is not threading.current_thread()
            ):
                self._flush_thread.join(timeout=self._drain_wait)
            # Final synchronous drain — anything the thread didn't pick up.
            self._drain_and_ship()
        except Exception:
            pass
        finally:
            with contextlib.suppress(Exception):
                self._on_close()
            with contextlib.suppress(Exception):
                atexit.unregister(self._atexit_ref)
            super().close()

    def _on_close(self) -> None:
        """Hook for subclasses to release resources (HTTP sessions, DB engines, …)."""

    # ------------------------------------------------------------------
    # Background flush loop
    # ------------------------------------------------------------------

    def _flush_loop(self) -> None:
        """Daemon thread body — flush on interval or when signalled."""
        while not self._stop_event.is_set():
            self._flush_now.wait(timeout=self._flush_interval)
            self._flush_now.clear()
            with contextlib.suppress(Exception):
                self._drain_and_ship()

    # ------------------------------------------------------------------
    # Drain + batch-split logic
    # ------------------------------------------------------------------

    def _drain_and_ship(self) -> None:
        """Pull records from the buffer and call ``_ship`` in batches.

        Respects both ``batch_size`` and ``max_batch_bytes`` (if set).  Loops
        until the buffer is empty so a single ``flush()`` call empties it even
        when it holds more than one batch worth of data.

        Waits for any drain already in progress, so this returns only once the
        earlier batches have shipped too.  The wait is bounded: ``logging.shutdown``
        flushes while holding the handler lock, which a sink that logs from
        ``_ship`` also needs.
        """
        if not self._drain_lock.acquire(timeout=self._drain_wait):
            Counters.bump_counter(f"{self._counter_prefix}.transport.drain_timeout")
            return
        try:
            self._ship_until_empty()
        finally:
            self._drain_lock.release()

    def _ship_until_empty(self) -> None:
        """Ship batch after batch until the buffer is empty. Call with the drain lock held."""
        while True:
            batch = self._take_batch()
            if not batch:
                return
            try:
                result = self._ship(batch)
            except Exception:
                Counters.bump_counter(f"{self._counter_prefix}.transport.error")
                return
            if result.ok:
                Counters.bump_counter(f"{self._counter_prefix}.transport.ok")
                Counters.bump_counter(f"{self._counter_prefix}.transport.records", result.count)
            else:
                Counters.bump_counter(f"{self._counter_prefix}.transport.error")

    def _take_batch(self) -> list[str]:
        """Remove up to ``batch_size`` records (and optionally ``max_batch_bytes``
        bytes) from the front of the buffer and return them as a list.

        Returns an empty list when the buffer is empty.  Thread-safe.
        """
        with self._lock:
            if not self._buffer:
                return []
            batch: list[str] = []
            nbytes = 0
            while self._buffer and len(batch) < self._batch_size:
                line = self._buffer[0]
                if self._max_batch_bytes is not None:
                    # +1 for the newline that joins lines on the wire.
                    line_bytes = len(line.encode("utf-8")) + 1
                    if batch and nbytes + line_bytes > self._max_batch_bytes:
                        # Adding this record would exceed the byte cap; stop
                        # here and leave it for the next batch.
                        break
                    nbytes += line_bytes
                self._buffer.popleft()
                batch.append(line)
            return batch

    # ------------------------------------------------------------------
    # Abstract interface for subclasses
    # ------------------------------------------------------------------

    def _ship(self, batch: list[str]) -> ShipResult:
        """Ship *batch* to the remote sink.

        Subclasses **must** override this method.  The base class calls it from
        the background thread (and from ``flush()``/``close()``).  Callers catch
        all exceptions, so subclasses may raise on unrecoverable errors — doing
        so causes the batch to be dropped and
        ``{counter_prefix}.transport.error`` to be incremented.

        Parameters
        ----------
        batch:
            A non-empty list of already-formatted log lines.  Do not modify it
            in place.

        Returns
        -------
        ShipResult
            ``ok=True, count=len(batch)`` on success; ``ok=False, count=0`` on
            failure.  Partial writes (if the sink supports them) may return
            ``ok=True, count=<partial>``.
        """
        raise NotImplementedError(  # pragma: no cover
            f"{type(self).__name__} must implement _ship(batch)"
        )
