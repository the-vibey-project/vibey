# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Internal buffered-shipper base for logging transports.

``_BufferedShipper`` is a ``logging.Handler`` base class that provides the
transport-agnostic machinery shared by every network/storage logging sink in
``vibey.infrastructure.bootstrap.services.transports``:

- **Never blocks** the calling thread — ``emit()`` only appends to an in-memory
  buffer; a daemon thread does the I/O.
- **Never raises** — every public method is wrapped; failures bump a counter and
  route through ``handleError``.
- **Bounded** — a ``deque(maxlen=…)`` drops the oldest record under sustained
  backpressure rather than growing without limit; drops are counted.
- **Flushes** on a configurable interval, when the buffer crosses ``batch_size``,
  when the buffer crosses ``max_batch_bytes``, and at process exit via ``atexit``.
- **Batches by bytes** — if ``max_batch_bytes`` is set, an in-progress batch is
  split before it crosses the limit (always ships at least one record per call).

Subclasses implement a single method::

    def _ship(self, batch: list[str]) -> ShipResult:
        ...

``_ship`` receives a list of already-formatted log lines (strings) and returns a
``ShipResult`` indicating success and record count.  It may raise; the base class
catches all exceptions, bumps ``{counter_prefix}.transport.error``, and continues.

``_BufferedShipper`` is **internal** (underscore-prefixed) and intentionally
absent from ``__all__``.  It is an implementation detail; application code never
imports it directly.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ShipResult:
    """Return value of :py:meth:`_BufferedShipper._ship`.

    Attributes
    ----------
    ok:
        ``True`` when the batch was accepted by the remote sink.
    count:
        Number of records successfully shipped (may be less than the batch size
        if the sink accepted a partial write — most sinks treat the batch as
        atomic, in which case ``count`` equals ``len(batch)`` on success and
        ``0`` on failure).
    """

    ok: bool
    count: int
