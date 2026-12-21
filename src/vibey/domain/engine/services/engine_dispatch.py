# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    pass
    from vibey.domain.engine.services.dispatch_measurement_judge import DispatchMeasurementJudge
from vibey.domain.engine.services.engine_dispatcher import EngineDispatcher
from vibey.domain.engine.services.interfaces.engine_dispatch_interface import (
    EngineDispatchInterface,
)
from vibey.domain.engine.services.utc_day import UtcDay


class EngineDispatch(EngineDispatchInterface):
    """Hybrid engine dispatch (ADR-0079, sub-doctrine 8.a's overflow clause).

    Today's selection, `singleton`, offers SWRR the first tier in `TIER_PREFERENCE` that can
    win a round -- the local tier whenever any local engine has weight, so every BUILD job
    queues behind the one local model slot and a paid engine runs only when no local engine
    can take the job at all. `hybrid` keeps sovereign the preference and adds one narrow
    path: a paid engine may take a job as **overflow** when every eligible local engine's
    declared slots are occupied, the job has waited at least the declared threshold, and the
    project has recorded fewer paid overflows this UTC day than its declared cap.

    Everything here is pure. The slots in use, how long the job has waited and how many
    overflows today's ledger holds are counted by the infrastructure and handed in as a
    `DispatchLoad`; the clock's reading arrives as a value. Nothing here reads a clock, a
    table or the environment.

    `auto` chooses between the two from a measurement of local-slot contention over the
    project's own recorded BUILD sessions (`DispatchMeasurementJudge`). A missing, stale,
    invalid or failed measurement resolves to `singleton`, as ADR-0074 requires of every
    measured dispatch choice.
    """

    MEASUREMENT_ALGORITHM: Final = "local-slot-contention/1"

    """The version of `DispatchMeasurementJudge.measure`. Part of every fingerprint, so a
measurement taken by another algorithm is never read as this one's."""

    @classmethod
    @functools.cache
    def engine_dispatcher(cls) -> EngineDispatcher:
        return EngineDispatcher()

    """The one dispatcher everything shares. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def utc_day(cls) -> UtcDay:
        return UtcDay()

    @classmethod
    @functools.cache
    def dispatch_measurement_judge(cls) -> DispatchMeasurementJudge:
        from vibey.domain.engine.services.dispatch_measurement_judge import DispatchMeasurementJudge

        return DispatchMeasurementJudge()

    """The one judge everything shares. Stateless, so one instance serves."""
