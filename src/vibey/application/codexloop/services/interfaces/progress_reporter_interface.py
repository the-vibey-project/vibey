# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Observability seams specific to codexloop's own design.

``Logger`` moved to ``vibey.application.runners.interfaces.observability``
(it converges verbatim across the runner family). ``ProgressReporter``,
``AuditLog``, ``Notifier``, and ``RunEventSink`` stay here: this runner
collapses/reshapes each of them (a single ``report`` method rather than
``turn_sent``/``waiting``/``finished``; ``append`` rather than ``record``;
a ``title``+``body`` ``notify`` rather than a single ``message``; no
``bind`` on the event sink at all) -- a genuine redesign, not a naming or
typing difference.

``StateBus`` extends the shared base with ``subscribe``, which only this
runner's concrete adapter implements -- the other three runners' StateBus
adapters do not implement it, so it cannot live on the shared Protocol
itself without breaking their conformance.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProgressReporterInterface(Protocol):
    def report(self, event: str, **detail: object) -> None: ...
