# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind changing a project's cycle caps (`vibey budget`).

Mirrors `vibey/domain/budget_caps.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under
TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cap_field import CapField


@runtime_checkable
class CycleCapsInterface(Protocol):
    """The caps in force for each of a project's cycles. `None` is uncapped."""

    max_dollars: float | None

    max_turns: int | None

    def value_of(self, cap: CapField) -> float | int | None: ...
