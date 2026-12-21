# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GhRemoteWorkflowForge` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.remote_report import RemoteReport
    from vibey.domain.engine.models.workflow_run import WorkflowRun
    from vibey.domain.engine.services.interfaces.remote_command_interface import (
        RemoteCommandInterface,
    )


@runtime_checkable
class GhRemoteWorkflowForgeInterface(Protocol):
    async def dispatch(self, command: RemoteCommandInterface) -> None: ...

    async def find(self, command_run_name: str) -> WorkflowRun | None: ...

    async def report(self, run_id: int) -> RemoteReport | None: ...

    @staticmethod
    def read_report(text: str) -> RemoteReport | None:
        """The report a run handed back, or None when it is not one (10.f: a report that cannot be read is never taken for the command having run)."""
        ...
