# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A vibey command run on the repository's own GitHub-hosted runners (ADR-0085).

`vibey -w <command>` (or `--workflows`) does not run `<command>` on this machine: it dispatches
`.github/workflows/vibey-remote.yml`, which runs the same command line with vibey on a GitHub
runner and hands back what it printed and its exit code. Every hub client reaches the
same path, through the CLI or through the hub's `/api/v1/workflows/runs` routes.

This module is the part with no I/O: which tokens of a command line are vibey's own global
options and so may carry the flag, the command that is sent, the id that finds its run again,
and what a run reports. Pure: no I/O, no clock, no randomness (the caller supplies the id).
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from vibey.domain.engine.models.remote_command_refused import RemoteCommandRefused
from vibey.domain.engine.services.interfaces.remote_command_interface import RemoteCommandInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.workflows_invocation import WorkflowsInvocation


@dataclass(frozen=True)
class RemoteCommand(RemoteCommandInterface):
    """One command line for the workflows: vibey's own arguments, without the flag.

    Declared by `interfaces/remote_command_interface.py::RemoteCommandInterface`."""

    WORKFLOWS_FLAGS: ClassVar[frozenset[str]] = frozenset({"-w", "--workflows"})

    """The flag that sends a command to the workflows."""

    VALUE_OPTIONS: ClassVar[frozenset[str]] = frozenset({"--log-level", "--log-file"})

    """vibey's global options that take a value as the next token."""

    argv: tuple[str, ...]
    request_id: str

    MAX_CHARS: ClassVar[int] = 4000
    """A workflow input carries far more, but a command line past this is not one a person
    types: the cap keeps a dispatch, and the run name it is found by, readable."""

    REQUEST_ID: ClassVar[re.Pattern[str]] = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{7,63}")

    def __post_init__(self) -> None:
        if not self.argv:
            raise RemoteCommandRefused("name a command to run on the workflows: vibey -w <command>")
        if any(token in RemoteCommand.WORKFLOWS_FLAGS for token in self.argv):
            raise RemoteCommandRefused("a command sent to the workflows cannot itself carry -w")
        if any("\x00" in token for token in self.argv):
            raise RemoteCommandRefused("a command line cannot carry a NUL character")
        if sum(len(token) + 1 for token in self.argv) > self.MAX_CHARS:
            raise RemoteCommandRefused(
                f"a command sent to the workflows is at most {self.MAX_CHARS} characters"
            )
        self.run_name_for(self.request_id)

    @property
    def run_name(self) -> str:
        """The run's name on the forge, which is how the run is found again."""
        return self.run_name_for(self.request_id)

    @classmethod
    def run_name_for(cls, request_id: str) -> str:
        """The run name a request id gives, refusing anything that is not a request id (it
        reaches the forge's query, so it is held to a plain shape first)."""
        if not cls.REQUEST_ID.fullmatch(request_id):
            raise RemoteCommandRefused(f"not a request id: {request_id!r}")
        return f"vibey {request_id}"

    @classmethod
    @functools.cache
    def workflows_invocation(cls) -> WorkflowsInvocation:
        from vibey.domain.engine.services.workflows_invocation import WorkflowsInvocation

        return WorkflowsInvocation()
