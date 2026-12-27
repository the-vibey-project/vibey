# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for checking that a plan's verification commands name real files.

Mirrors `vibey/domain/plan_references.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seam is declared over are imported under TYPE_CHECKING
only.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class VerificationCommandsInterface(Protocol):
    """What the checker reads of an item's verification: the commands, in order."""

    @property
    def commands(self) -> tuple[str, ...]: ...
