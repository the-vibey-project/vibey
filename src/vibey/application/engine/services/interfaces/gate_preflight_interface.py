# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.unstarted_command import UnstartedCommand


class GatePreflightInterface(Protocol):
    async def missing(self, job: JobRecord) -> tuple[UnstartedCommand, ...]:
        """The planned verification commands of this job's cycle whose program is not there."""
        ...

    async def check(self, job: JobRecord) -> HumanGateRequest | None:
        """The gate to park on when a planned verification command of this job's cycle
        names a program that is not there; `None` when every one resolves."""
        ...
