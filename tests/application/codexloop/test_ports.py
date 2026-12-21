# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each application port has a fake that structurally satisfies its Protocol."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from time import monotonic

import pytest
from vibey.application.runners.services.interfaces.api_gateway_interface import ApiGatewayInterface

from tests.application.codexloop.fakes import (
    FakeAgentGateway,
    FakeApiGateway,
    FakeAuditLog,
    FakeCapacityProbe,
    FakeClock,
    FakeLogger,
    FakeNotifier,
    FakeProgressReporter,
    FakeRunControl,
    FakeRunEventSink,
    FakeRunResources,
    FakeRunSnapshotSink,
    FakeRunStateStore,
    FakeSavePointStore,
    FakeSessionLock,
    FakeSleeper,
    FakeStateBus,
    FakeThreadCatalog,
)
from vibey.application.codexloop.services.interfaces.agent_gateway_interface import (
    AgentGatewayInterface,
)
from vibey.application.codexloop.services.interfaces.audit_log_interface import AuditLogInterface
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
from vibey.application.codexloop.services.interfaces.run_resources_interface import (
    RunResourcesInterface,
)
from vibey.application.codexloop.services.interfaces.run_snapshot_sink_interface import (
    RunSnapshotSinkInterface,
)
from vibey.application.codexloop.services.interfaces.save_point_store_interface import (
    SavePointStoreInterface,
)
from vibey.application.codexloop.services.interfaces.state_bus_interface import StateBusInterface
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

NOW = datetime(2026, 8, 13, 12, 0, tzinfo=UTC)

_PROTOCOL_CASES: list[tuple[str, object, type[object]]] = [
    ("Clock", FakeClock(NOW), ClockInterface),
    ("Sleeper", FakeSleeper(FakeClock(NOW)), SleeperInterface),
    ("AgentGateway", FakeAgentGateway(), AgentGatewayInterface),
    ("CapacityProbe", FakeCapacityProbe(), CapacityProbeInterface),
    ("ThreadCatalog", FakeThreadCatalog(), ThreadCatalogInterface),
    ("ProgressReporter", FakeProgressReporter(), ProgressReporterInterface),
    ("AuditLog", FakeAuditLog(), AuditLogInterface),
    ("Notifier", FakeNotifier(), NotifierInterface),
    ("Logger", FakeLogger(), LoggerInterface),
    ("RunStateStore", FakeRunStateStore(), RunStateStoreInterface),
    ("SessionLock", FakeSessionLock(), SessionLockInterface),
    ("RunControl", FakeRunControl(), RunControlInterface),
    ("RunEventSink", FakeRunEventSink(), RunEventSinkInterface),
    ("StateBus", FakeStateBus(), StateBusInterface),
    ("SavePointStore", FakeSavePointStore(), SavePointStoreInterface),
    ("RunSnapshotSink", FakeRunSnapshotSink(), RunSnapshotSinkInterface),
    ("ApiGateway", FakeApiGateway(), ApiGatewayInterface),
    ("RunResources", FakeRunResources(), RunResourcesInterface),
]


@pytest.mark.parametrize(
    ("fake", "protocol"),
    [(fake, protocol) for _, fake, protocol in _PROTOCOL_CASES],
    ids=[name for name, _, _ in _PROTOCOL_CASES],
)
def test_fake_structurally_satisfies_protocol(fake: object, protocol: type[object]) -> None:
    assert isinstance(fake, protocol)


def test_fake_clock_advance_moves_now_by_delta() -> None:
    clock = FakeClock(NOW)
    clock.advance(timedelta(hours=2))
    assert clock.now() == NOW + timedelta(hours=2)


async def test_fake_sleeper_seven_day_wait_advances_clock_with_zero_wall_time() -> None:
    clock = FakeClock(NOW)
    sleeper = FakeSleeper(clock)
    target = NOW + timedelta(days=7)

    started = monotonic()
    await sleeper.sleep_until(target)
    elapsed = monotonic() - started

    assert clock.now() == target
    assert sleeper.requested == [target]
    assert elapsed < 0.05


async def test_fake_sleeper_does_not_rewind_clock_when_target_is_in_the_past() -> None:
    clock = FakeClock(NOW)
    sleeper = FakeSleeper(clock)
    past = NOW - timedelta(days=1)

    await sleeper.sleep_until(past)

    assert clock.now() == NOW
    assert sleeper.requested == [past]
