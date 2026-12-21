# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for loop membership.

Mirrors `vibey/domain/loop.py` (ADR-0016). Interfaces declare; they never consume. The
domain types the seam is declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from vibey.domain.engine.engine import EngineDescriptor, EngineId, Loop
    from vibey.domain.engine.rotation import Candidate


@runtime_checkable
class LoopMembershipInterface(Protocol):
    """Which loop an engine belongs to, and how candidates divide between the loops."""

    def loop_of(self, descriptor: EngineDescriptor) -> Loop:
        """The loop that drives the engine, derived from its tier."""
        ...

    def split(self, candidates: Sequence[Candidate]) -> Mapping[Loop, tuple[Candidate, ...]]:
        """Both loops as keys, in loop order; each keeps the input order; none maps to `()`."""
        ...

    def default_adapter(self, loop: Loop) -> EngineId:
        """The loop's default adapter (8.b)."""
        ...
