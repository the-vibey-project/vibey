# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import ClassVar

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.model_declaration import ModelDeclaration
from vibey.domain.engine.models.seat_config import SeatConfig
from vibey.domain.engine.services.engine_loop import EngineLoop
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.domain.engine.services.sovereign_model import SovereignModel


@dataclass(frozen=True, slots=True)
class LoopConfig(LoopConfigInterface):
    """One loop's settings. `default_model` is sovereignloop's; paidloop's is None."""

    #: Context windows of the sovereign designation's builds, when `model_context` is silent.
    MODEL_CONTEXT_DEFAULTS: ClassVar[Mapping[str, int]] = MappingProxyType(
        {"gpt-oss:20b": 131_072, SovereignModel.default_sovereign_tag(): 131_072}
    )
    #: Neither table names the model; equal to Config.DEFAULT_LOCAL_CONTEXT_WINDOW.
    DEFAULT_MODEL_CONTEXT: ClassVar[int] = 32_768

    models: tuple[str, ...] = ()
    default_model: str | None = None
    model_context: Mapping[str, int] = field(default_factory=dict)
    capacity: int = 1
    router_prefetch: int = 16
    delivery_limit: int = 3
    consumer_timeout_seconds: int = 21_600
    residency_max_wait_seconds: float = 900.0
    residency_min_hold_runs: int = 1
    unload_on_switch: bool = True
    schedule_interval_seconds: float = 5.0
    route_wait_seconds: int = 30
    run_queue_wait_seconds: int = 3_600
    run_deadline_seconds: int = 21_600
    supersede_grace_seconds: int = 30
    stale_lock_seconds: int = 300
    probe_timeout_seconds: int = 10
    doctor_probe_timeout_seconds: int = 120
    publish_progress: bool = True
    seats: Mapping[str, SeatConfig] = field(default_factory=dict)

    def effective_models(self, loop: Loop) -> tuple[str, ...]:
        """The seats: the named models, else the loop's one default (8.b)."""
        if self.models:
            return self.models
        if loop is Loop.SOVEREIGNLOOP:
            return (self.default_model or SovereignModel.default_sovereign_tag(),)
        return (EngineLoop.DEFAULT_ADAPTER[Loop.PAIDLOOP].value,)

    def prefetch_for(self, seat_name: str) -> int:
        seat = self.seats.get(seat_name)
        if seat is not None and seat.prefetch is not None:
            return seat.prefetch
        return self.capacity

    def context_for(self, model: str) -> int:
        default = self.MODEL_CONTEXT_DEFAULTS.get(model, self.DEFAULT_MODEL_CONTEXT)
        return self.model_context.get(model, default)

    def declarations(self) -> tuple[ModelDeclaration, ...]:
        if self.default_model is None:
            return ()
        names = self.models or (self.default_model,)
        return tuple(ModelDeclaration(name, self.context_for(name)) for name in names)
