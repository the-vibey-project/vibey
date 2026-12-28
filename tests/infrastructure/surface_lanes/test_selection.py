# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One key chooses queued or direct surfaces, loudly and with no fallback (draft ADR-0047 §2)."""

from __future__ import annotations

from typing import Any

import pytest

from tests.fakes.observability import RecordingLogger
from tests.fakes.surface_lanes import RecordingSurfaceLaneClient
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.interfaces.surface_transport_selector_interface import (
    SurfaceTransportSelectorInterface,
)
from vibey.infrastructure.engine.services.surface_transport_selector import (
    SurfaceTransportSelector,
)

QUEUED = {
    SurfaceName.TRACKER: "QueuedTracker",
    SurfaceName.DOCS: "QueuedDocs",
    SurfaceName.SECRETS: "QueuedSecrets",
    SurfaceName.FILES: "QueuedFiles",
    SurfaceName.EMAIL: "QueuedEmail",
    SurfaceName.SMS: "QueuedSms",
    SurfaceName.MESSAGING: "QueuedMessaging",
    SurfaceName.CONFIGURATION: "QueuedConfigStore",
    SurfaceName.CACHE: "QueuedCache",
    SurfaceName.BLOB: "QueuedBlob",
    SurfaceName.SIEM: "QueuedSiem",
}


class _Lanes:
    """The lane-client factory, counting what it builds."""

    def __init__(self) -> None:
        self.built: list[RecordingSurfaceLaneClient] = []

    def __call__(self) -> RecordingSurfaceLaneClient:
        self.built.append(RecordingSurfaceLaneClient())
        return self.built[-1]


def _selector(
    *,
    lanes: _Lanes,
    logger: RecordingLogger,
    transport: str = "direct",
    amqp_url: str | None = None,
    direct: DirectSurfaceFactory | None = None,
    **extra: Any,
) -> SurfaceTransportSelector:
    return SurfaceTransportSelector(
        settings=SurfacesConfig(transport=transport),
        direct=direct or DirectSurfaceFactory(None),
        bus=extra.pop("bus", InMemoryBus()),
        amqp_url=amqp_url,
        lane_client=lanes,
        logger=logger,
        **extra,
    )


def _with_a_tracker() -> DirectSurfaceFactory:
    from tests.infrastructure.surface_lanes.test_direct_factory import _config

    config = _config()
    only_tracker = type(config)(
        project=config.project,
        tracker=TrackerConfig(url="http://plane", token="t", workspace_slug="w", project_id="p"),
    )
    return DirectSurfaceFactory(only_tracker)


def test_direct_builds_no_lane_client_and_says_8f_is_not_held() -> None:
    lanes, logger = _Lanes(), RecordingLogger()

    selected = _selector(lanes=lanes, logger=logger, direct=_with_a_tracker()).select()

    assert selected.transport == "direct"
    assert type(selected.tracker).__name__ == "PlaneTrackerAdapter"
    assert type(selected.docs).__name__ == "InMemoryDocs"
    assert selected.lane_client is None
    assert lanes.built == []
    assert [line.event for line in logger.lines] == ["surface.transport.direct"]


def test_direct_after_the_flip_warns_about_real_surfaces_only() -> None:
    logger = RecordingLogger()

    _selector(
        lanes=_Lanes(), logger=logger, direct=_with_a_tracker(), default_transport="queue"
    ).select()

    (line,) = logger.lines
    assert (line.level, line.event) == ("warning", "surface.transport.direct")
    assert line.fields["surfaces"] == ["tracker"]
    assert line.fields["message"] == (
        "sub-doctrine 8.f is not held: these surfaces are reached in-process, not through "
        "their lanes (VIBEY_SURFACES_TRANSPORT=direct)"
    )


def test_direct_after_the_flip_is_quiet_when_nothing_is_real() -> None:
    logger = RecordingLogger()

    _selector(lanes=_Lanes(), logger=logger, default_transport="queue").select()

    assert logger.lines == []


def test_direct_is_quiet_while_it_is_the_default() -> None:
    logger = RecordingLogger()

    selected = _selector(
        lanes=_Lanes(), logger=logger, direct=_with_a_tracker(), default_transport="direct"
    ).select()

    assert selected.transport == "direct"
    assert logger.lines == []


@pytest.mark.parametrize("url", [None, "", "   "])
def test_queue_without_a_url_names_both_remedies(url: str | None) -> None:
    lanes = _Lanes()

    with pytest.raises(SurfaceTransportNotConfigured) as raised:
        _selector(lanes=lanes, logger=RecordingLogger(), transport="queue", amqp_url=url).select()

    assert "VIBEY_BUS_AMQP_URL" in str(raised.value)
    assert "VIBEY_SURFACES_TRANSPORT=direct" in str(raised.value)
    assert lanes.built == []


async def test_queue_builds_every_queued_adapter_over_one_client() -> None:
    lanes, logger = _Lanes(), RecordingLogger()

    selected = _selector(
        lanes=lanes, logger=logger, transport="queue", amqp_url="amqp://broker/"
    ).select()

    (client,) = lanes.built
    assert selected.transport == "queue"
    assert selected.lane_client is client
    for surface, name in QUEUED.items():
        assert type(getattr(selected, surface.config_table)).__name__ == name
    await selected.cache.delete("k")
    await selected.siem.send_event("events", {"a": 1})
    assert [call[0] for call in client.calls] == [SurfaceName.CACHE, SurfaceName.SIEM]
    (line,) = logger.lines
    assert (line.level, line.event) == ("info", "surface.transport.queue")
    assert line.fields["surfaces"] == sorted(surface.value for surface in SurfaceName)


@pytest.mark.parametrize("transport", ["direct", "queue"])
def test_the_bus_is_always_direct(transport: str) -> None:
    bus = InMemoryBus()

    selected = _selector(
        lanes=_Lanes(),
        logger=RecordingLogger(),
        transport=transport,
        amqp_url="amqp://broker/",
        bus=bus,
    ).select()

    assert selected.bus is bus


def test_an_unknown_transport_is_refused() -> None:
    selector = _selector(lanes=_Lanes(), logger=RecordingLogger(), transport="carrier-pigeon")

    with pytest.raises(ValueError, match="carrier-pigeon"):
        selector.select()


def test_selector_satisfies_its_interface() -> None:
    selector = _selector(lanes=_Lanes(), logger=RecordingLogger())

    assert isinstance(selector, SurfaceTransportSelectorInterface)
