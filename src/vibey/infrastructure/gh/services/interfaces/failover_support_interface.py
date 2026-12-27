# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FailoverSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.failover_config import FailoverConfig


@runtime_checkable
class FailoverSupportInterface(Protocol):
    @staticmethod
    def load(path: Path | None = ...) -> FailoverConfig:
        """Read the machine-level config; a missing file is a disabled engine, not an error."""
        ...

    @staticmethod
    def probe(command: str, timeout: int = ...) -> bool:
        """Exit 0 within the timeout = alive. Everything else — including a hang — is down."""
        ...

    @staticmethod
    def step(paid_ok: bool, seat_active: bool) -> str:
        """The whole policy, pure: the paid lane leads whenever it answers."""
        ...

    @staticmethod
    def run_once(
        cfg: FailoverConfig, state_path: Path | None = ..., report: Callable[[str], object] = ...
    ) -> str:
        """One probe, one decision, one transition. Returns the action taken."""
        ...

    @staticmethod
    def run(
        cfg: FailoverConfig,
        state_path: Path | None = ...,
        once: bool = ...,
        report: Callable[[str], object] = ...,
        sleep: Callable[[float], object] = ...,
    ) -> None:
        """The supervised loop: what a LaunchAgent or systemd unit runs."""
        ...
