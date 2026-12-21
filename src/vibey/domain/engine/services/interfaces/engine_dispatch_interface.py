# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineDispatch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.dispatch_measurement_judge_interface import (
        DispatchMeasurementJudgeInterface,
    )
    from vibey.domain.engine.services.interfaces.engine_dispatcher_interface import (
        EngineDispatcherInterface,
    )
    from vibey.domain.engine.services.interfaces.utc_day_interface import UtcDayInterface


@runtime_checkable
class EngineDispatchInterface(Protocol):
    @classmethod
    def engine_dispatcher(cls) -> EngineDispatcherInterface: ...

    @classmethod
    def utc_day(cls) -> UtcDayInterface: ...

    @classmethod
    def dispatch_measurement_judge(cls) -> DispatchMeasurementJudgeInterface: ...
