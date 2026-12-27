# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for loop membership.

Mirrors `vibey/domain/loop.py` (ADR-0016). Interfaces declare; they never consume. The
domain types the seam is declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.candidate import Candidate
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.loop import Loop


@runtime_checkable
class LoopMembershipInterface(Protocol):
    """Which loop an engine belongs to, and how candidates divide between the loops."""

    def loop_of(self, descriptor: Any) -> Loop:
        """The loop that drives the engine, derived from its tier."""
        ...

    def split(self, candidates: Sequence[Candidate]) -> Mapping[Loop, tuple[Candidate, ...]]:
        """Both loops as keys, in loop order; each keeps the input order; none maps to `()`."""
        ...

    def default_adapter(self, loop: Loop) -> EngineId:
        """The loop's default adapter (8.b)."""
        ...
