# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A bounded factor on an engine's rotation weight, from what was measured (8.g).

It reads success and failure counts and latency only. It never reads or produces a
`resets_at`, and a capacity rejection is not a failure sample: credits are not a rate limit.
"""

from collections.abc import Mapping, Sequence
from statistics import fmean, median

from vibey.domain.engine.models.engine_evidence import EngineEvidence
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.evidence_band import EvidenceBand
from vibey.domain.engine.services.interfaces.evidence_weighting_interface import (
    EvidenceWeightingInterface,
)


class EvidenceWeighting(EvidenceWeightingInterface):
    def __init__(self, band: EvidenceBand | None = None) -> None:
        self._band = band if band is not None else EvidenceBand()

    def factors(self, evidence: Sequence[EngineEvidence]) -> Mapping[EngineId, float]:
        """One factor per engine, in input order. 1.0 until the evidence supports more."""
        factors: dict[EngineId, float] = {}
        for item in evidence:
            if item.engine_id in factors:
                raise ValueError(f"duplicate engine_id: {item.engine_id}")
            factors[item.engine_id] = 1.0
        measured = [
            (item.engine_id, item.successes / item.samples, item.median_latency_s)
            for item in evidence
            if item.samples >= self._band.min_samples and item.median_latency_s is not None
        ]
        # A comparison needs two sides.
        if len(measured) < 2:
            return factors
        mean_rate = fmean(rate for _, rate, _ in measured)
        middle = median(latency for _, _, latency in measured)
        share = self._band.success_share
        for engine_id, rate, latency in measured:
            success = rate / mean_rate if mean_rate else 1.0
            speed = middle / latency
            raw = success**share * speed ** (1 - share)
            clamped = min(self._band.ceiling, max(self._band.floor, raw))
            factors[engine_id] = round(clamped, 4)
        return factors
