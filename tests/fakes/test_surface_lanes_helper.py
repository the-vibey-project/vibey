# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-process surface lane the contract suite runs every surface port through."""

from __future__ import annotations

from tests.fakes.surface_lanes import InProcessSurfaceLane
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker


async def test_in_process_lane_answers_and_settles() -> None:
    backend = InMemoryEmail()
    async with InProcessSurfaceLane(SurfaceName.EMAIL, backend) as lane:
        await lane.port.send_email("ops@example.org", "s", "b")  # type: ignore[attr-defined]
        await lane.settled()
        assert len(backend.sent) == 1


async def test_in_process_lane_stops_cleanly() -> None:
    lane = InProcessSurfaceLane(SurfaceName.TRACKER, InMemoryTracker())
    async with lane:
        assert await lane.port.create_ticket("t", "d")  # type: ignore[attr-defined]
    assert lane.stopped
