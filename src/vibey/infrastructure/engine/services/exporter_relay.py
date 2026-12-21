# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.services.interfaces.exporter_relay_interface import (
    ExporterRelayInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.otel import Otel


class ExporterRelay(ExporterRelayInterface):
    """Calls one hook on the optional exporter, and never lets it fail the caller.

    Telemetry is a side channel: a collector that is down, slow or misconfigured must
    cost a job nothing. A failure is logged -- once per hook, so an outage that fails
    every span says so once rather than flooding the log -- and swallowed. With no
    exporter (the default) every call is a no-op.
    """

    def __init__(self, exporter: TelemetryExporterInterface | None) -> None:
        self._exporter = exporter
        self._warned: set[str] = set()

    def call(self, hook: str, *args: object) -> None:
        if self._exporter is None:
            return
        try:
            getattr(self._exporter, hook)(*args)
        except Exception as exc:  # nothing here may raise: that is the point of the relay
            if hook not in self._warned:
                self._warned.add(hook)
                Otel._LOG.warning(
                    "OpenTelemetry export failed in %s (%s: %s); further %s failures are "
                    "not logged",
                    hook,
                    type(exc).__name__,
                    exc,
                    hook,
                )
