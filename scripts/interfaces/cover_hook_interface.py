# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams of scripts/cover_hook.py: declared here, consumed there (ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HookResult:
    """What the command did: its status, what it printed, and whether it was cut off."""

    returncode: int
    output: str = ""
    timed_out: bool = False


class HookRunnerInterface(Protocol):
    """Runs one command from the repository root, giving up after `timeout` seconds."""

    def run(self, argv: Sequence[str], *, timeout: float) -> HookResult: ...


class CoverHookInterface(Protocol):
    """The authoring hook: after a source file is edited, say what of the edit nothing covers."""

    def target(self, event: Mapping[str, object]) -> str | None:
        """The repository-relative path an edit event names, if it is one worth checking."""
        ...

    def run(self, event: Mapping[str, object]) -> str:
        """The message to show the author: empty when the edit is covered or not checkable."""
        ...
