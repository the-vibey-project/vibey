# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.failure_class import FailureClass


@runtime_checkable
class DefectTriageInterface(Protocol):
    """Records each failure, and turns an exhaustion gate into a `defect` gate when the
    failures it follows were all one failure."""

    async def record(self, job: JobRecord, failure_class: FailureClass, detail: str) -> None:
        """Never raises: a failure that cannot be recorded is said at warning."""
        ...

    async def triage(self, job: JobRecord, request: HumanGateRequest) -> HumanGateRequest:
        """`request` itself unless it is a grant-offering exhaustion gate and the job's last
        failures share one signature; then the `defect` gate, which offers no grant. Never
        raises: history that cannot be read leaves `request` as it was."""
        ...
