# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import structlog

from vibey.domain.engine.models.correlation_id import CorrelationId
from vibey.infrastructure.engine.services.engine_logging import EngineLogging
from vibey.infrastructure.engine.services.interfaces.correlation_log_context_interface import (
    CorrelationLogContextInterface,
)


class CorrelationLogContext(CorrelationLogContextInterface):
    """Puts one delivery's correlation id on every log line inside its scope.

    Ambient rather than threaded through call sites: a delivery crosses six
    phases, several handlers and any number of repositories, and a parameter
    every one of them has to remember to pass is a parameter one of them will
    not. ``merge_contextvars`` is already the first processor in the shared
    chain, so a binding here reaches all three sinks -- human console, JSON
    console and the optional file -- and survives an ``await``.

    structlog's context vars, not ``vibey_bootstrap``'s ``correlation_scope``
    (ADR-0017): that package is deliberately not a dependency of ``vibey`` --
    it carries the Azure SDK and OpenTelemetry -- and its ``CorrelationFilter``
    attaches to stdlib ``LogRecord`` attributes, which this module's
    ``ProcessorFormatter`` pipeline does not render. Reaching for it here would
    add a dependency graph to gain nothing.

    **Nothing in production enters this scope yet, and that is disclosed rather
    than implied.** Issue #89 has two halves: every event of a delivery carrying
    one id, and every log line carrying it too. The first is live at every write
    site; this is the second, and it is built, conformance-checked and tested
    but not yet entered -- so today's log lines still carry no
    ``correlation_id``. The scope belongs at the job execution boundary in
    ``WorkerLoop``, which cannot reach this class directly: ``application/`` may
    not import ``infrastructure/``, so wiring it needs an application-side port
    and a binding in the composition root, and that is its own change rather
    than a line added here. Recording the gap keeps two readings apart -- "this
    delivery emitted no correlated lines" and "nothing emits correlated lines
    yet" are different facts, and only the second is true.
    """

    def __init__(self, field: str = EngineLogging.CORRELATION_LOG_FIELD) -> None:
        self._field = field

    @property
    def field(self) -> str:
        """The key the id is rendered under."""
        return self._field

    def bind(self, correlation_id: CorrelationId) -> None:
        structlog.contextvars.bind_contextvars(**{self._field: str(correlation_id.value)})

    def clear(self) -> None:
        structlog.contextvars.unbind_contextvars(self._field)

    @contextmanager
    def bound(self, correlation_id: CorrelationId) -> Iterator[str]:
        """Bind for the duration of the block, restoring whatever was bound
        before it however the block ends.

        ``structlog.contextvars.bound_contextvars`` rather than
        ``bind`` + ``finally: clear``: clearing *unbinds*, so leaving an inner
        scope would erase an outer delivery's binding instead of putting it
        back, and every later line in the outer scope would silently lose the
        id -- exactly the property this class exists to guarantee. structlog
        already saves and restores the prior token; reimplementing it produced
        a strictly worse primitive (ADR-0017: if the dependency already does
        it, use it).
        """
        value = str(correlation_id.value)
        with structlog.contextvars.bound_contextvars(**{self._field: value}):
            yield value
