# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CommandGuard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.blocked_match import BlockedMatch


@runtime_checkable
class CommandGuardInterface(Protocol):
    @staticmethod
    def scan_command(command: Sequence[str] | str) -> BlockedMatch | None:
        """Scans a command string or argv sequence against destructive rules."""
        ...
