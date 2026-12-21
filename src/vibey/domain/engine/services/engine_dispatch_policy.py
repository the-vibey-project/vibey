# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_dispatch_config import EngineDispatchConfig

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.mode_source import ModeSource
from vibey.domain.engine.services.interfaces.engine_dispatch_policy_interface import (
    EngineDispatchPolicyInterface,
)


@dataclass(frozen=True, slots=True)
class EngineDispatchPolicy(EngineDispatchPolicyInterface):
    """The resolved policy one selection runs under: `mode` is never `auto` here."""

    mode: DispatchMode
    overflow_after_seconds: int
    paid_daily_cap: int
    slot_poll_seconds: int
    slots: Mapping[EngineId, int] = field(default_factory=dict)
    source: ModeSource = ModeSource.DECLARED
    reason: str = ""

    def __post_init__(self) -> None:
        if self.mode is DispatchMode.AUTO:
            raise ValueError("a resolved dispatch policy is singleton or hybrid, never auto")

    def slots_for(self, engine_id: EngineId, tier: EngineTier) -> int:
        """The engine's declared concurrent slots, or its tier's default."""
        declared = self.slots.get(engine_id)
        if declared is not None:
            return declared
        return (
            Config.DEFAULT_LOCAL_ENGINE_SLOTS
            if tier is EngineTier.LOCAL
            else Config.DEFAULT_PAID_ENGINE_SLOTS
        )

    @classmethod
    def from_config(
        cls,
        config: EngineDispatchConfig,
        mode: DispatchMode,
        *,
        source: ModeSource = ModeSource.DECLARED,
        reason: str = "",
    ) -> EngineDispatchPolicy:
        """The policy `config` declares, run in `mode`. Slots for an engine this vibey does
        not know are dropped: no candidate can carry that id."""
        slots = {
            engine: count
            for name, count in config.slots.items()
            if (engine := Engine.engine_id_parser().known(name)) is not None
        }
        return cls(
            mode=mode,
            overflow_after_seconds=config.overflow_after_seconds,
            paid_daily_cap=config.paid_daily_cap,
            slot_poll_seconds=config.slot_poll_seconds,
            slots=slots,
            source=source,
            reason=reason,
        )
