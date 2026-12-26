# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Capability first, popularity last (runbook 21).

"Fit gates; attention ranks." A candidate that fails a gate is not rescued by being popular, and
an empty ranking is a correct answer: it is "the quiet bar", a day that ships nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.explorer.models.gate_verdict import GateVerdict
from vibey.domain.explorer.services.interfaces.capability_scorer_interface import (
    CapabilityScorerInterface,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from vibey.domain.explorer.models.candidate import Candidate
    from vibey.domain.explorer.models.candidate_features import CandidateFeatures


class CapabilityScorer(CapabilityScorerInterface):
    """Stateless and pure, so its judgement can be inspected and property-tested."""

    def gate(self, features: CandidateFeatures) -> GateVerdict:
        failed = features.fit.failed
        if not features.bounded:
            failed += ("bounded",)
        if not features.verifiable:
            failed += ("verifiable",)
        return GateVerdict(not failed, failed)

    def rank(self, scored: Sequence[tuple[Candidate, CandidateFeatures]]) -> list[Candidate]:
        passing = [pair for pair in scored if self.gate(pair[1]).passed]
        passing.sort(key=lambda pair: (-pair[1].attention, pair[0].source_url))
        return [candidate for candidate, _ in passing]
