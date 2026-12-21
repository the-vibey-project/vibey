# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Application interfaces — every Protocol implemented by infrastructure/ and
never imported from it.

One module per collaborator family so a reader can find the seam by what it
does rather than by scrolling one long file. `application/ports.py` re-exports
this package unchanged, so existing imports keep working.

See docs/architecture/overview.md for the onion rule this enforces:
application/ knows the SHAPE of a collaborator, never its concrete type.
"""

from __future__ import annotations

from vibey.application.claudeloop.interfaces.agent import (
    AgentGateway,
    CapacityProbe,
    RunResources,
    SessionCatalog,
)
from vibey.application.claudeloop.interfaces.class_contracts import (
    AutonomousRunnerInterface,
    BackendStatusInterface,
    ToolCallStatusInterface,
    TurnOutcomeInterface,
)
from vibey.application.claudeloop.interfaces.doctor import DoctorEnvironment
from vibey.application.claudeloop.interfaces.observability import (
    AuditLog,
    Notifier,
    ProgressReporter,
    RunEventSink,
)
from vibey.application.claudeloop.interfaces.storage import (
    RunSnapshotSink,
    SavePointStore,
)
from vibey.application.runners.interfaces import (
    ApiGateway,
    Clock,
    ControlInbox,
    Logger,
    RunControl,
    RunStateStore,
    SessionLock,
    Sleeper,
    StateBus,
    StreamUi,
)

__all__ = [
    "AgentGateway",
    "AutonomousRunnerInterface",
    "ApiGateway",
    "AuditLog",
    "BackendStatusInterface",
    "CapacityProbe",
    "Clock",
    "ControlInbox",
    "DoctorEnvironment",
    "Logger",
    "Notifier",
    "ProgressReporter",
    "RunControl",
    "RunEventSink",
    "RunResources",
    "RunSnapshotSink",
    "RunStateStore",
    "SavePointStore",
    "SessionCatalog",
    "SessionLock",
    "Sleeper",
    "StateBus",
    "StreamUi",
    "ToolCallStatusInterface",
    "TurnOutcomeInterface",
]
