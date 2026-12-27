# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey gates`.

Mirrors `vibey/cli/gates.py` (ADR-0016). Interfaces declare; they never consume. The types
the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class GatesPresenterInterface(Protocol):
    """Renders open gates: for a person first, a program second. `names` holds the name of
    every gate's project."""

    def gates(
        self,
        gates: Sequence[HumanGateRecord],
        names: Mapping[UUID, str],
        *,
        scope: str | None = ...,
    ) -> list[str]:
        """One paragraph per gate, oldest first: its project, kind, prompt, and the command
        that answers it. `scope` is the one project's name when the list is that project's."""
        ...

    def gates_json(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> str:
        """`{"gates": [...]}`: one object per gate, with the keys a client reads."""
        ...
