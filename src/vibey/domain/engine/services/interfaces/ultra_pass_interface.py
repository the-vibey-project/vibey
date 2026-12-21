# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind ULTRA (ADR-0063).

Mirrors `vibey/domain/ultra.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.ultra_pass_interface import UltraPassInterface


@runtime_checkable
class UltraPassInterface(Protocol):
    """One improvement pass of one work item, numbered from 1."""

    work_item_id: str

    number: int

    def next(self) -> UltraPassInterface:
        """The pass after this one."""
        ...

    def job_key(self, project_id: UUID, cycle: int) -> str:
        """One job per (project, cycle, item, pass)."""
        ...
