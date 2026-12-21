# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.engine_controls import EngineControls
    from vibey.domain.engine.models.engine_invocation import EngineInvocation
    from vibey.domain.engine.models.event_log import EventLog
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.domain.engine.services.interfaces.engine_affordances_interface import (
        EngineAffordancesInterface,
    )


@runtime_checkable
class EngineDescriptorInterface(Protocol):
    engine_id: object

    binary: str

    min_version: str

    state_dir: str

    done_marker: str

    auth_env: tuple[str, ...]

    capabilities: frozenset[object]

    effort_projection: Mapping[Effort, EngineInvocation]

    session_verb: str

    isolation_flags: Mapping[IsolationLevel, tuple[str, ...]]

    launch_flags: tuple[str, ...]

    cost_per_mtok_in: float

    cost_per_mtok_out: float

    context_window: int

    base_weight: int

    supports_cwd_flag: bool

    plan_flag: str | None

    tier: object

    doctor_args: tuple[str, ...]

    env_passthrough: tuple[str, ...]

    affordances: EngineAffordancesInterface

    controls: EngineControls

    events: EventLog

    def invoke(self, effort: Effort) -> EngineInvocation: ...

    def saturates_at(self, effort: Effort) -> bool: ...
