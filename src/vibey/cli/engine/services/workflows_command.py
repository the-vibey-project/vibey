# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey -w <command>` / `vibey --workflows <command>`: run it on GitHub's runners (ADR-0085).

The flag is read by the `vibey` entry point before the command line is parsed (`main.run`),
because it changes where every command runs, not what one command does: the command line,
without the flag, goes to `.github/workflows/vibey-remote.yml`, which runs it with vibey on a
GitHub-hosted runner and hands back what it printed and its exit code. This prints them as
the command would have, so `vibey -w status --json | jq` reads the same as `vibey status
--json | jq`. Where it ran is said on stderr.

Settings are the environment's (`VIBEY_WORKFLOWS_*`, `RemoteWorkflowsSettingsLoader`): which
repository, which workflow, which branch, how often to look and how long to wait.
"""

from __future__ import annotations

import asyncio
import functools
import os
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from typing import Final, TextIO

from vibey.application.engine.services.interfaces.remote_command_service_interface import (
    RemoteCommandServiceInterface,
)
from vibey.application.engine.services.remote_command_service import RemoteCommandService
from vibey.cli.engine.services.interfaces.workflows_command_interface import (
    WorkflowsCommandInterface,
)
from vibey.domain.engine.models.remote_command_refused import RemoteCommandRefused
from vibey.domain.engine.models.remote_state import RemoteState
from vibey.infrastructure.engine.models.gh_workflows_error import GhWorkflowsError
from vibey.infrastructure.engine.services.gh_remote_workflow_forge import GhRemoteWorkflowForge
from vibey.infrastructure.engine.services.remote_workflows_settings_loader import (
    RemoteWorkflowsSettingsLoader,
)


class WorkflowsCommand(WorkflowsCommandInterface):
    """Implements `WorkflowsCommandInterface`. Declared by
    `interfaces/workflows_interface.py`."""

    TIMED_OUT: Final[int] = 124

    def __init__(
        self,
        *,
        environ: Mapping[str, str] | None = None,
        service: Callable[[Mapping[str, str]], RemoteCommandServiceInterface] | None = None,
        out: TextIO | None = None,
        err: TextIO | None = None,
    ) -> None:
        self._environ = environ
        self._service = service or self.default_service
        self._out = out
        self._err = err

    @staticmethod
    def default_service(environ: Mapping[str, str]) -> RemoteCommandServiceInterface:
        settings = RemoteWorkflowsSettingsLoader().load(environ)
        return RemoteCommandService(
            GhRemoteWorkflowForge(settings),
            new_id=lambda: uuid.uuid4().hex,
            sleep=asyncio.sleep,
            poll_seconds=settings.poll_seconds,
            timeout_seconds=settings.timeout_seconds,
        )

    def run(self, argv: Sequence[str]) -> int:
        out = self._out or sys.stdout
        err = self._err or sys.stderr
        try:
            service = self._service(self._environ if self._environ is not None else os.environ)
            status = asyncio.run(service.run(argv))
        except (RemoteCommandRefused, ValueError) as refused:
            print(f"vibey -w: {refused}", file=err)
            return 2
        except GhWorkflowsError as failed:
            print(f"vibey -w: {failed}", file=err)
            return 1
        if status.url:
            print(f"vibey -w: ran on GitHub: {status.url}", file=err)
        if status.state is RemoteState.DONE and status.exit_code is not None:
            out.write(status.stdout)
            err.write(status.stderr)
            typed: int = status.exit_code
            return typed
        print(f"vibey -w: {status.detail or status.state.value}", file=err)
        return WorkflowsCommand.TIMED_OUT if not status.finished else 1

    @classmethod
    @functools.cache
    def workflows(cls) -> WorkflowsCommand:
        return WorkflowsCommand()

    """What `vibey -w` runs. Annotated with the interface so `mypy --strict` checks the class
against its declared seam."""
