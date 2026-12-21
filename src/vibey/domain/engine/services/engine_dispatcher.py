# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.services.rotation import Rotation

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.dispatch_load import DispatchLoad
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.dispatch_plan import DispatchPlan
from vibey.domain.engine.models.slot_hold import SlotHold
from vibey.domain.engine.models.slot_occupancy import SlotOccupancy
from vibey.domain.engine.services.engine_dispatch_policy import EngineDispatchPolicy
from vibey.domain.engine.services.interfaces.engine_dispatcher_interface import (
    EngineDispatcherInterface,
)
from vibey.domain.engine.services.overflow_grounds import OverflowGrounds


class EngineDispatcher(EngineDispatcherInterface):
    """Plans which candidates a selection may offer SWRR. Pure; no state.

    Declared by `interfaces/engine_dispatch_interface.py::EngineDispatcherInterface`.
    """

    def plan(
        self,
        candidates: Sequence[Candidate],
        policy: EngineDispatchPolicy,
        load: DispatchLoad,
    ) -> DispatchPlan | SlotHold:
        if policy.mode is not DispatchMode.HYBRID:
            return DispatchPlan(Rotation.preferred_tier(candidates))
        local = tuple(
            c for c in candidates if c.tier is EngineTier.LOCAL and c.effective_weight > 0
        )
        if not local:
            # No local engine can take the job at all: today's fallback, which 8.a's
            # floor already allows, unchanged and not counted as overflow.
            return DispatchPlan(Rotation.preferred_tier(candidates))
        free_local = tuple(c for c in local if self._free(c, policy, load))
        if free_local:
            return DispatchPlan(free_local)
        grounds = OverflowGrounds(
            local=tuple(
                SlotOccupancy(
                    engine_id=c.engine_id,
                    in_flight=load.in_flight.get(c.engine_id, 0),
                    slots=policy.slots_for(c.engine_id, c.tier),
                )
                for c in local
            ),
            waited_seconds=load.waited_seconds,
            overflow_after_seconds=policy.overflow_after_seconds,
            paid_daily_cap=policy.paid_daily_cap,
            paid_overflow_today=load.paid_overflow_today,
        )
        paid_free = tuple(
            c
            for c in candidates
            if c.tier is not EngineTier.LOCAL
            and c.effective_weight > 0
            and self._free(c, policy, load)
        )
        if not paid_free or grounds.cap_remaining == 0:
            # Overflow cannot happen: the job waits for local, as it always has.
            return DispatchPlan(Rotation.preferred_tier(candidates))
        if load.waited_seconds < policy.overflow_after_seconds:
            remaining = math.ceil(policy.overflow_after_seconds - load.waited_seconds)
            return SlotHold(
                retry_after_seconds=max(1, min(remaining, policy.slot_poll_seconds)),
                grounds=grounds,
            )
        return DispatchPlan(Rotation.preferred_tier(paid_free), overflow=grounds)

    @staticmethod
    def _free(candidate: Candidate, policy: EngineDispatchPolicy, load: DispatchLoad) -> bool:
        taken = load.in_flight.get(candidate.engine_id, 0)
        return taken < policy.slots_for(candidate.engine_id, candidate.tier)
