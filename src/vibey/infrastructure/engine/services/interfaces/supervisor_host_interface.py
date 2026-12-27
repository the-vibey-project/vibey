# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SupervisorHostInterface(Protocol):
    """One platform's places, and its service manager's answer about one unit."""

    platform: str
    uid: int

    def unit_dir(self) -> Path:
        """Where the service manager looks for this user's units."""
        ...

    def unit_path(self, label: str, out: Path | None = ...) -> Path: ...

    def default_log_dir(self) -> Path: ...

    def default_env_file(self) -> Path: ...

    def volatile_roots(self) -> tuple[str, ...]:
        """Directories a reboot or the system empties (10.h)."""
        ...

    def state(self, label: str) -> str:
        """`running`, `stopped...`, `not loaded`, or `unknown: ...`; never a guess."""
        ...

    def load_commands(self, labels: Sequence[str], units: Sequence[Path]) -> list[str]:
        """The operator's own commands that load the units; vibey never runs them."""
        ...

    def unload_commands(self, labels: Sequence[str]) -> list[str]:
        """The commands that stop and unload these labels in the user's own domain, as
        `vibey acp` says them after loading its units (ADR-0101)."""
        ...
