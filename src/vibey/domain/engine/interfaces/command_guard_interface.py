# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind classifying a shell command before a run executes it.

Mirrors `vibey/domain/command_guard.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.command_guard import CommandVerdict


@runtime_checkable
class CommandClassifierInterface(Protocol):
    def classify(self, command: Sequence[str] | str) -> CommandVerdict:
        """A typed verdict for one command line: allowed, or the rule, severity and reason.
        A tripwire for the unambiguous, not a sandbox (`command_guard.py`'s module note)."""
        ...
