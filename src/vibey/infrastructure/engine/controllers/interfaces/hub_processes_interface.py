# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HubProcesses` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HubProcessesInterface(Protocol):
    def alive(self, pid: int) -> bool:
        """Whether a process with this id exists. A process owned by another account is alive but not ours to signal, so it reads as alive."""
        ...

    def terminate(self, pid: int) -> bool:
        """Asks the process to stop (SIGTERM). False when it is already gone."""
        ...

    def spawn(self, argv: Sequence[str], log: Path, *, cwd: Path) -> int:
        """Starts `argv` detached from this terminal and session, in `cwd` (made owner-only when missing), its output appended to `log`, and returns its process id. Closing the program that started it, or its terminal, does not stop it."""
        ...

    @classmethod
    def hub_processes(cls) -> HubProcessesInterface: ...
