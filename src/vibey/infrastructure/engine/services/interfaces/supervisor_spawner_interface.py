# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of starting a run's detached instance. Interfaces declare; they never consume."""

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SupervisorSpawnerInterface(Protocol):
    async def spawn(
        self,
        *,
        request_file: Path,
        config_path: Path | None,
        log_path: Path,
        env: Mapping[str, str],
        cwd: Path,
    ) -> int:
        """Start the instance for one written request and return its pid, without waiting."""
        ...
