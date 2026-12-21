# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.defect_triage_interface import (
        DefectTriageInterface,
    )
    from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
        GateNoticeServiceInterface,
    )
    from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface


@runtime_checkable
class WorkerGateSeamsInterface(Protocol):
    """Composes the gate-notice service and defect triage a worker runs with."""

    def compose(
        self, resources: object, logger: LoggerInterface
    ) -> tuple[GateNoticeServiceInterface, DefectTriageInterface | None]:
        """The notice service always; the triage only when the resources carry a failure
        history to read."""
        ...
