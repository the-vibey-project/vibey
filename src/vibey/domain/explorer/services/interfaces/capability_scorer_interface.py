# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which candidates are worth working on, and in what order."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence

    from vibey.domain.explorer.models.candidate import Candidate
    from vibey.domain.explorer.models.candidate_features import CandidateFeatures
    from vibey.domain.explorer.models.gate_verdict import GateVerdict


@runtime_checkable
class CapabilityScorerInterface(Protocol):
    def gate(self, features: CandidateFeatures) -> GateVerdict: ...

    def rank(self, scored: Sequence[tuple[Candidate, CandidateFeatures]]) -> list[Candidate]: ...
