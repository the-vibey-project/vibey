# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Driver` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DriverInterface(Protocol):
    @staticmethod
    def hook_cmd(config: Any = ...) -> None:
        """Run by Claude Code's StopFailure hook; reads the hook's JSON on stdin."""
        ...

    @staticmethod
    def probe_cmd(cwd: Any = ..., config: Any = ...) -> None:
        """Probe the paid model when due; hand back only after a recorded success."""
        ...

    @staticmethod
    def status_cmd(cwd: Any = ..., config: Any = ...) -> None:
        """The driver's failover state, read from its ledger."""
        ...

    @staticmethod
    def timer_cmd(out: Path, platform: str = ..., cwd: Any = ..., config: Any = ...) -> None:
        """Write the probe's launchd agent or systemd user timer."""
        ...

    @staticmethod
    def hook_config_cmd() -> None:
        """Print the settings.json block that runs `vibey driver hook` on StopFailure."""
        ...
