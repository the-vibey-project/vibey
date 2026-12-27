# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams behind `vibey -w`: the forge that runs a command on its workflows, and the
service the CLI and the hub drive it through (ADR-0085). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.remote_report import RemoteReport
    from vibey.domain.engine.models.workflow_run import WorkflowRun


@runtime_checkable
class RemoteWorkflowForgeInterface(Protocol):
    """The forge whose GitHub-hosted runners run a vibey command."""

    async def dispatch(self, command: Any) -> None:
        """Start the remote-command workflow for `command`. Raises when the forge refuses."""
        ...

    async def find(self, command_run_name: str) -> WorkflowRun | None:
        """The run carrying this name, or None while the forge has not shown it yet."""
        ...

    async def report(self, run_id: int) -> RemoteReport | None:
        """What a finished run handed back, or None when it handed back nothing readable."""
        ...
