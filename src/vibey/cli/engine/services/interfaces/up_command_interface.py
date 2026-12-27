# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind `vibey up`.

Mirrors `vibey/cli/up.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class UpCommandInterface(Protocol):
    """Brings up what runs vibey on this computer: database reachable, loop services, hub, one worker."""

    def run(
        self,
        *,
        timeout: float,
        install_postgres: bool,
        hub: bool,
        worker: bool,
        loops: bool,
        worker_args: Sequence[str],
        log: Path | None,
        dry_run: bool,
    ) -> None:
        """Raises `DatabaseNotConfigured` when `VIBEY_PG_URL` is unset and `typer.Exit(1)`
        when the database cannot be reached (and, with `install_postgres`, could not be
        brought up)."""
        ...
