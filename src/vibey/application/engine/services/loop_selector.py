# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The outer rotation layer (ADR-0046 §2): which loop takes a BUILD job."""

from collections.abc import Mapping

from vibey.application.engine.contracts.loop_decision import LoopDecision
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.services.interfaces.loop_selector_interface import (
    LoopSelectorInterface,
)
from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.exclusion_reason import ExclusionReason
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.engine_loop import EngineLoop
from vibey.domain.engine.services.interfaces.loop_membership_interface import (
    LoopMembershipInterface,
)
from vibey.domain.engine.services.loop_membership import LoopMembership


class LoopSelector(LoopSelectorInterface):
    """sovereignloop whenever it holds a candidate of positive weight, paidloop only when it
    cannot (sub-doctrine 8.a): a deterministic preference, never a round robin. No affinity
    crosses loops, so a warm paid session never outranks a sovereign adapter (8.a over
    ADR-0005's affinity). Pure: no I/O, no clock, raises nothing."""

    NO_WEIGHT_DETAIL = "eligible, but its effective weight is 0"

    def __init__(
        self,
        *,
        descriptors: Mapping[EngineId, EngineDescriptor],
        membership: LoopMembershipInterface | None = None,
    ) -> None:
        self._membership = membership if membership is not None else LoopMembership()
        self._sovereign_ids = frozenset(
            engine_id.value
            for engine_id, descriptor in descriptors.items()
            if self._membership.loop_of(descriptor) is Loop.SOVEREIGNLOOP
        )

    def choose(
        self, weighted: WeightedCandidates, *, excluded: Mapping[Loop, str] | None = None
    ) -> LoopDecision | None:
        skipped = excluded or {}
        by_loop = self._membership.split(weighted.candidates)
        for loop_id in EngineLoop.LOOP_PREFERENCE:
            candidates = by_loop[loop_id]
            if loop_id not in skipped and any(c.effective_weight > 0 for c in candidates):
                return LoopDecision(
                    loop_id,
                    candidates,
                    self.sovereign_exclusions(weighted, excluded=skipped),
                )
        return None

    def sovereign_exclusions(
        self, weighted: WeightedCandidates, *, excluded: Mapping[Loop, str] | None = None
    ) -> tuple[AdapterExclusion, ...]:
        """The selector's own reasons for sovereign engines, then, for each sovereign
        candidate, no weight or an unroutable loop. Empty for one that could take the job."""
        unroutable = (excluded or {}).get(Loop.SOVEREIGNLOOP)
        found = [e for e in weighted.exclusions if e.engine_id in self._sovereign_ids]
        for candidate in self._membership.split(weighted.candidates)[Loop.SOVEREIGNLOOP]:
            engine = candidate.engine_id.value
            if candidate.effective_weight == 0:
                found.append(
                    AdapterExclusion(
                        engine, ExclusionReason.NO_WEIGHT, detail=self.NO_WEIGHT_DETAIL
                    )
                )
            elif unroutable is not None:
                found.append(
                    AdapterExclusion(engine, ExclusionReason.UNROUTABLE, detail=unroutable)
                )
        return tuple(found)
