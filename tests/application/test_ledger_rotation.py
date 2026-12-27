# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `ledger.rotate` sweep and handler (vibey#114): copy-first, nothing removed."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from tests.application.fakes import FakeJobRepository
from tests.fakes.ledger_rotation import OneSegmentSealer, RotationWorld
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.ledger_rotate_handler import LedgerRotateHandler
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.ledger_segment import LedgerSegment

CONFIG = {"ledger": {"standard_n": 10, "segment_records": 64}}


async def test_the_sweep_enqueues_one_window_once() -> None:
    world = RotationWorld(CONFIG, rows=200)
    sweep = world.sweep()

    (window,) = await sweep.run(world.project_id)
    assert await sweep.run(world.project_id) == ()

    (job,) = await world.jobs.list_for_cycle(world.project_id, cycle=0, kind="ledger.rotate")
    assert window.subject == "1-64"
    assert job.phase is Phase.BUILD
    assert job.payload == {"first_seq": 1, "last_seq": 64, "codec": "jsonl+zlib"}
    assert job.max_attempts == 7


async def test_the_sweep_moves_on_once_the_window_is_sealed() -> None:
    world = RotationWorld(CONFIG, rows=200)
    await world.sweep().run(None)
    world.record.sealed = 64

    (window,) = await world.sweep().run(None)

    assert window.subject == "65-128"


async def test_the_sweep_is_due_once_per_interval() -> None:
    world = RotationWorld(CONFIG, rows=200)
    sweep = world.sweep()

    assert await sweep.run_if_due(None) != None  # noqa: E711 - () differs from None
    assert await sweep.run_if_due(None) is None
    world.clock.advance(timedelta(seconds=60))
    assert await sweep.run_if_due(None) == ()


async def test_the_sweep_leaves_a_project_that_did_not_declare_it_alone() -> None:
    world = RotationWorld({}, rows=10_000)

    assert await world.sweep().run(world.project_id) == ()
    assert await world.sweep().run(uuid4()) == ()


async def test_the_sweep_reports_a_table_it_cannot_honour() -> None:
    world = RotationWorld({"ledger": {"retire": True}}, rows=10_000)

    assert await world.sweep().run(None) == ()

    assert world.log.events == ["ledger.rotation_failed"]


async def test_the_sweep_skips_a_phase_it_does_not_know() -> None:
    world = RotationWorld(CONFIG, rows=200)
    world.projects.record = replace(world.projects.record, phase=UnrecognizedPhase("later"))

    assert await world.sweep().run(None) == ()


async def test_one_run_seals_the_window_and_records_it_once() -> None:
    world = RotationWorld(CONFIG, rows=80)
    job = world.rotate_job(1, 64)

    first = await world.handler().handle(job)
    world.clock.advance(timedelta(seconds=5))
    second = await world.handler().handle(job)

    assert isinstance(first, Success) and isinstance(second, Success)
    ((kind, payload),) = world.record.events
    assert kind is EventKind.LEDGER_SEGMENT_SEALED
    assert (payload["first_seq"], payload["last_seq"], payload["records"]) == (1, 64, 64)
    assert payload["bytes_in"] > payload["bytes_out"] > 0
    assert payload["ratio"] == round(payload["bytes_in"] / payload["bytes_out"], 4)
    assert payload["duration_ms"] == 0
    (segment,) = await world.segments.segments_for_project(world.project_id)
    assert payload["segment_digest"] == segment.digest
    assert len(await world.ledger.all_for_project(world.project_id)) == 80


async def test_a_codec_this_vibey_does_not_write_is_refused() -> None:
    world = RotationWorld(CONFIG, rows=80)
    job = world.rotate_job(1, 64, codec="zstd")

    outcome = await world.handler().handle(job)

    assert isinstance(outcome, Failure)
    assert await world.segments.segments_for_project(world.project_id) == ()


def test_the_handler_is_what_the_queue_runs() -> None:
    world = RotationWorld(CONFIG, rows=0)

    assert isinstance(world.handler(), LedgerRotateHandler)
    assert isinstance(world.jobs, FakeJobRepository)


async def test_the_sweep_waits_until_a_whole_window_is_old_enough() -> None:
    world = RotationWorld(CONFIG, rows=73)

    assert await world.sweep().run(None) == ()


async def test_a_segment_without_a_manifest_is_not_recorded_as_measured() -> None:
    world = RotationWorld(CONFIG, rows=80)
    bare = LedgerSegment.seal(
        project_id=world.project_id, first_seq=1, last_seq=64, codec="jsonl+zlib", data=b"x"
    )
    handler = LedgerRotateHandler(
        sealer=OneSegmentSealer(bare), record=world.record, clock=world.clock
    )

    outcome = await handler.handle(world.rotate_job(1, 64))

    assert isinstance(outcome, Failure)
    assert world.record.events == []


def test_a_rotation_job_holds_a_fifteen_minute_lease() -> None:
    assert BootstrapSupport.lease_for_kind("ledger.rotate") == timedelta(minutes=15)
