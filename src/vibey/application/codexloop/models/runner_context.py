# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

from vibey.application.codexloop.services.interfaces.agent_gateway_interface import (
    AgentGatewayInterface,
)
from vibey.application.codexloop.services.interfaces.capacity_probe_interface import (
    CapacityProbeInterface,
)
from vibey.application.codexloop.services.interfaces.notifier_interface import NotifierInterface
from vibey.application.codexloop.services.interfaces.progress_reporter_interface import (
    ProgressReporterInterface,
)
from vibey.application.codexloop.services.interfaces.run_event_sink_interface import (
    RunEventSinkInterface,
)
from vibey.application.codexloop.services.interfaces.run_snapshot_sink_interface import (
    RunSnapshotSinkInterface,
)
from vibey.application.codexloop.services.interfaces.thread_catalog_interface import (
    ThreadCatalogInterface,
)
from vibey.application.runners.services.interfaces.clock_interface import ClockInterface
from vibey.application.runners.services.interfaces.logger_interface import LoggerInterface
from vibey.application.runners.services.interfaces.run_control_interface import RunControlInterface
from vibey.application.runners.services.interfaces.run_state_store_interface import (
    RunStateStoreInterface,
)
from vibey.application.runners.services.interfaces.session_lock_interface import (
    SessionLockInterface,
)
from vibey.application.runners.services.interfaces.sleeper_interface import SleeperInterface
from vibey.domain.codexloop.models.budget import Budget
from vibey.domain.codexloop.models.effort import Effort
from vibey.domain.codexloop.models.wind_down_policy import WindDownPolicy
from vibey.domain.codexloop.services.adaptive_wait_policy import AdaptiveWaitPolicy
from vibey.domain.codexloop.services.control_support import ControlSupport
from vibey.domain.codexloop.services.handoff_marker import HandoffMarker


@dataclass
class RunnerContext:
    """Ports and knobs the runner needs. Unused collaborators may be omitted."""

    clock: ClockInterface
    sleeper: SleeperInterface
    gateway: AgentGatewayInterface
    probe: CapacityProbeInterface
    store: RunStateStoreInterface
    control: RunControlInterface[ControlSupport.ControlCommand]
    catalog: ThreadCatalogInterface | None = None
    lock: SessionLockInterface | None = None
    write_artifact: Callable[[str, str], None] | None = None
    notifier: NotifierInterface | None = None
    reporter: ProgressReporterInterface | None = None
    budget: Budget = field(
        default_factory=lambda: Budget(max_turns=None, max_dollars=None, max_wall_clock=None)
    )
    wait_policy: AdaptiveWaitPolicy | None = None
    max_wait: timedelta | None = None
    logger: LoggerInterface | None = None
    handoff_marker_writer: Callable[[HandoffMarker], None] | None = None
    snapshot_sink: RunSnapshotSinkInterface | None = None
    event_sink: RunEventSinkInterface | None = None
    wind_down_policy: WindDownPolicy = field(default_factory=WindDownPolicy)
    run_id: str = "anonymous"
    cwd: str = "."
    model: str = "unknown"
    effort: Effort = Effort.MEDIUM
