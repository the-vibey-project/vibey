# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""One run a loop started as a subprocess. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path

    from vibey.domain.engine.models.run_control_command import RunControlCommand


@runtime_checkable
class LocalRunInterface(Protocol):
    """A started run (ADR-0046 §3)."""

    @property
    def pid(self) -> int:
        """The process id; the run leads its own process group."""
        ...

    @property
    def run_dir(self) -> Path | None:
        """The runner's run directory, when the request named one."""
        ...

    async def wait(self, timeout: float | None) -> int | None:
        """The exit code, or None when the run is still going after `timeout` seconds."""
        ...

    async def stop(self, grace_seconds: float) -> None:
        """Ask the run to stop, and kill its process group if it outlives the grace."""
        ...

    async def release(self) -> None:
        """Remove the container or VM the run was isolated in, if any."""
        ...

    def control(self, command: RunControlCommand, text: str | None) -> bool:
        """Deliver a command to the run's inbox; False when it cannot be delivered."""
        ...

    def output(self) -> tuple[str | None, str | None]:
        """The captured stdout and stderr tails of an ended probe, else (None, None)."""
        ...

    def meta_status(self) -> str | None:
        """The status the runner wrote in `meta.json`, when it wrote one."""
        ...
