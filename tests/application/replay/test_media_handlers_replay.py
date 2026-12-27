# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replay cases for the media generation handlers: delivering a job twice leaves the
world as one delivery did (the provider-side idempotency key, the asset record, the file and
the spend are all the same after the second)."""

from dataclasses import replace
from pathlib import Path

import pytest

from tests.application.fakes import FakeJobRepository
from tests.application.media_fakes import FakeProvider
from tests.application.replay.harness import (
    ReplayCase,
    ReplayRig,
    assert_replay_is_idempotent,
    jobs_content,
)
from tests.application.test_media_handler import ASSET, World, world
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_job_state import MediaJobState


def _snapshot(w: World, provider: FakeProvider, delivered):  # type: ignore[no-untyped-def]
    return {
        "records": {k: v.to_data() for k, v in sorted(w.assets.records.items(), key=str)},
        "files": {str(k): v.content for k, v in sorted(w.assets.files.items(), key=str)},
        "spend": dict(w.spend.entries),
        "cursors": {str(k): v for k, v in w.cursors.state.items()},
        "provider_keys": sorted({key for _, key in provider.generated}),
        "jobs": jobs_content(w.jobs, delivered),
    }


def _rig(build_job, prepare=None) -> ReplayRig:  # type: ignore[no-untyped-def]
    provider = FakeProvider(submitted_state=MediaJobState.RUNNING)
    base = world(provider)
    job = build_job(base)
    w = replace(base, jobs=FakeJobRepository([job]))
    if prepare is not None:
        prepare(w)
    return w, provider, job


def _generate(scratch: Path) -> ReplayRig:
    w, provider, job = _rig(lambda base: base.job())
    return ReplayRig(
        handler=w.generate(),
        job=job,
        jobs=w.jobs,
        redeliver=w.generate,
        snapshot=lambda: _snapshot(w, provider, job.id),
    )


def _poll(scratch: Path) -> ReplayRig:
    def running(w: World) -> None:
        w.assets.records[(w.project, 1, ASSET, 1)] = MediaAssetRecord(
            ASSET,
            1,
            "fake",
            "d" * 64,
            MediaAssetState.RUNNING,
            operation_id="op-1",
        )

    w, provider, job = _rig(lambda base: base.job(MediaHandler.POLL_KIND), running)
    return ReplayRig(
        handler=w.poll(),
        job=job,
        jobs=w.jobs,
        redeliver=w.poll,
        snapshot=lambda: _snapshot(w, provider, job.id),
    )


# The census reads `kind="..."` of each ReplayCase( inside CASES by AST (see the design/deploy
# replay module): a string literal, in the tuple the parametrized test runs.
CASES = (
    ReplayCase(
        name="an asset is selected, reserved and submitted", kind="media_generate", build=_generate
    ),
    ReplayCase(
        name="a running operation is polled and its file written", kind="media_poll", build=_poll
    ),
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.kind}: {case.name}")
async def test_a_redelivered_media_job_leaves_what_one_delivery_left(
    case: ReplayCase, tmp_path: Path
) -> None:
    await assert_replay_is_idempotent(case, tmp_path)
