# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every surface call is timed, and stated once per period (#663)."""

from datetime import timedelta
from typing import Protocol, runtime_checkable

import pytest

from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import (
    SecretsPortInterface,
)
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.models.measured_surface import MeasuredSurface
from vibey.infrastructure.engine.repositories.in_memory_cache import InMemoryCache
from vibey.infrastructure.engine.repositories.in_memory_config_store import InMemoryConfigStore
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.in_memory_docs import InMemoryDocs
from vibey.infrastructure.engine.services.in_memory_email import InMemoryEmail
from vibey.infrastructure.engine.services.in_memory_files import InMemoryFiles
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.in_memory_siem import InMemorySiem
from vibey.infrastructure.engine.services.in_memory_sms import InMemorySms
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.interfaces.surface_meter_interface import (
    SurfaceMeterInterface,
)
from vibey.infrastructure.engine.services.surface_meter import SurfaceMeter


class _Ticks:
    """A monotonic clock that gives each scripted reading in turn."""

    def __init__(self, *durations: float) -> None:
        self._readings = [edge for seconds in durations for edge in (0.0, seconds)]

    def __call__(self) -> float:
        return self._readings.pop(0)


async def test_a_wrapped_surface_still_satisfies_its_port_and_works() -> None:
    meter = SurfaceMeter(clock=FakeClock())

    wrapped = meter.wrap("cache", InMemoryCache(), CachePortInterface)

    assert isinstance(wrapped, CachePortInterface)
    assert isinstance(wrapped, MeasuredSurface)
    assert wrapped.surface == "cache"
    assert isinstance(wrapped.inner, InMemoryCache)
    await wrapped.set("k", "v")
    assert await wrapped.get("k") == "v"


async def test_collect_summarizes_each_operation_and_resets_the_window() -> None:
    clock = FakeClock()
    meter = SurfaceMeter(clock=clock, monotonic=_Ticks(0.1, 0.2, 0.4), instance="w1")
    opened = clock.now()
    wrapped = meter.wrap("cache", InMemoryCache(), CachePortInterface)
    await wrapped.set("k", "v")
    await wrapped.get("k")
    await wrapped.get("k")
    clock.advance(timedelta(seconds=10))

    get, set_ = await meter.collect()

    assert (get.subject.kind, get.subject.name) == (SubjectKind.SURFACE, "cache.get")
    assert set_.subject.name == "cache.set"
    assert (get.outcome, get.detail, get.instance) == (MeasuredOutcome.OK, "", "w1")
    assert (get.started_at, get.ended_at) == (opened, clock.now())
    readings = {r.metric: r.value for r in get.readings}
    assert readings[Metric.COUNT] == 2
    assert readings[Metric.ERRORS] == 0
    assert readings[Metric.THROUGHPUT_PER_SECOND] == 0.2
    assert readings[Metric.LATENCY_P50_SECONDS] == 0.2
    assert readings[Metric.LATENCY_MAX_SECONDS] == 0.4
    assert {r.metric: r.value for r in set_.readings}[Metric.COUNT] == 1
    assert await meter.collect() == ()


async def test_a_failing_call_is_counted_and_reraised() -> None:
    meter = SurfaceMeter(clock=FakeClock())
    wrapped = meter.wrap("cache", InMemoryCache(), CachePortInterface)

    with pytest.raises(TypeError):
        await wrapped.get()  # type: ignore[call-arg]

    (failed,) = await meter.collect()
    assert failed.outcome is MeasuredOutcome.FAILED
    assert failed.detail == "1 of 1 calls failed"


@runtime_checkable
class _Sync(Protocol):
    def size(self) -> int: ...


def test_only_async_protocols_can_be_wrapped() -> None:
    meter = SurfaceMeter(clock=FakeClock())

    with pytest.raises(TypeError, match=r"_Sync\.size is not async"):
        meter.wrap("x", object(), _Sync)


def test_the_generated_class_is_built_once_per_protocol() -> None:
    meter = SurfaceMeter(clock=FakeClock())

    first = meter.wrap("cache", InMemoryCache(), CachePortInterface)
    second = meter.wrap("cache", InMemoryCache(), CachePortInterface)

    assert type(first) is type(second)


@pytest.mark.parametrize(
    ("inner", "protocol"),
    [
        (InMemoryBlob, BlobPortInterface),
        (InMemoryBus, BusPortInterface),
        (InMemoryCache, CachePortInterface),
        (InMemoryConfigStore, ConfigStorePortInterface),
        (InMemoryDocs, DocsPortInterface),
        (InMemoryEmail, EmailPortInterface),
        (InMemoryFiles, FilesPortInterface),
        (InMemoryMessaging, MessagingPortInterface),
        (InMemorySecrets, SecretsPortInterface),
        (InMemorySiem, SiemPortInterface),
        (InMemorySms, SmsPortInterface),
        (InMemoryTracker, IssueTrackerPortInterface),
    ],
)
def test_every_surface_port_can_be_wrapped(inner: type, protocol: type) -> None:
    wrapped = SurfaceMeter(clock=FakeClock()).wrap("s", inner(), protocol)

    assert isinstance(wrapped, protocol)


def test_the_meter_satisfies_its_interfaces() -> None:
    meter = SurfaceMeter(clock=FakeClock())

    assert isinstance(meter, MeasurementSourceInterface)
    assert isinstance(meter, SurfaceMeterInterface)
    assert meter.name == "surfaces"


async def test_an_uncollected_meter_keeps_a_bounded_sample_and_exact_counts() -> None:
    """A process with no ticker (the hub) never collects: what it holds must not grow."""
    meter = SurfaceMeter(clock=FakeClock())
    for index in range(5_000):
        meter.observe("cache", "get", 9.0 if index == 4_000 else 0.001, failed=index % 10 == 0)

    assert meter.retained <= 1_024

    (found,) = await meter.collect()
    readings = {r.metric: r.value for r in found.readings}
    assert readings[Metric.COUNT] == 5_000
    assert readings[Metric.ERRORS] == 500
    assert readings[Metric.LATENCY_MAX_SECONDS] == 9.0
    assert found.detail == "500 of 5000 calls failed; percentiles from 1024 sampled calls"
    assert meter.retained == 0


async def test_the_sample_replaces_an_earlier_call_only_when_the_draw_lands_inside_it() -> None:
    draws = iter([0, 2])
    meter = SurfaceMeter(clock=FakeClock(), sample_limit=2, randbelow=lambda _: next(draws))
    for seconds in (1.0, 2.0, 3.0, 4.0):
        meter.observe("cache", "get", seconds, failed=False)

    (found,) = await meter.collect()

    readings = {r.metric: r.value for r in found.readings}
    assert readings[Metric.LATENCY_P50_SECONDS] == 2.0
    assert readings[Metric.LATENCY_P95_SECONDS] == 3.0
    assert readings[Metric.LATENCY_MAX_SECONDS] == 4.0
    assert found.detail == "percentiles from 2 sampled calls"


def test_a_meter_must_keep_at_least_one_sample() -> None:
    with pytest.raises(ValueError, match="at least one"):
        SurfaceMeter(clock=FakeClock(), sample_limit=0)
