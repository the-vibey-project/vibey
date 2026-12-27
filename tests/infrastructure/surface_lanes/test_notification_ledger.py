# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An operator notification over the queued transport lands in its project's ledger (#1013)."""

from __future__ import annotations

from pathlib import Path

from tests.infrastructure.surface_lanes.test_client import Harness
from tests.infrastructure.surface_lanes.test_dispatcher import Lane
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.notification_service import NotificationService
from vibey.infrastructure.engine.services.queued_messaging import QueuedMessaging
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)


async def test_a_queued_notification_is_ledgered_in_its_project(tmp_path: Path) -> None:
    caller = Harness()
    room = InMemoryMessaging()
    lane = Lane(
        SurfaceName.MESSAGING,
        executor=SurfaceOperationHandler(
            adapter=room, settings=SurfacesConfig(), clock=caller.clock
        ),
        client=caller.amqp,
    )
    await lane.open()
    await caller.amqp.consume("vibey.surface.messaging", prefetch=1, handler=lane.dispatcher.handle)
    project = await lane.projects.create("p", tmp_path, max_cycles=3, config={})
    await lane.projects.transition(project.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
    service = NotificationService(
        messaging=QueuedMessaging(caller.client),
        messaging_room="!room:test",
        caller=caller.scope,
    )

    result = await service.notify(
        project_id=project.project_id,
        kind="human_gate_raised",
        title="Human Gate Raised",
        message="answer the gate",
        config={"notifications": {"enabled": True}},
    )

    assert result["messaging"] is True
    assert [sent["channel_id"] for sent in room.sent] == ["!room:test"]
    (event,) = lane.ledger.events
    assert event.kind is EventKind.SURFACE_OPERATION_RECORDED
    assert event.project_id == project.project_id
