# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A redelivered `ledger.rotate` job seals nothing twice and records nothing twice."""

from pathlib import Path

import pytest

from tests.application.replay.harness import (
    ReplayCase,
    ReplayRig,
    assert_replay_is_idempotent,
    jobs_content,
)
from tests.fakes.ledger_rotation import RotationWorld


def _ledger_rotate(scratch: Path) -> ReplayRig:
    world = RotationWorld({}, rows=64)
    job = world.rotate_job(1, 64)
    world.jobs.store.jobs[job.id] = job = world.ready(job)

    return ReplayRig(
        handler=world.handler(),
        job=job,
        jobs=world.jobs,
        redeliver=world.handler,
        snapshot=lambda: {
            "events": list(world.record.events),
            "segments": world.segments.stored(),
            "jobs": jobs_content(world.jobs, job.id),
        },
    )


# The census reads `kind="..."` of each ReplayCase( inside CASES by AST: a string literal, in
# the tuple the parametrized test runs.
CASES = (ReplayCase(name="one sealed window", kind="ledger_rotate", build=_ledger_rotate),)


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.kind}: {case.name}")
async def test_a_redelivered_rotation_leaves_what_one_delivery_left(
    case: ReplayCase, tmp_path: Path
) -> None:
    await assert_replay_is_idempotent(case, tmp_path)
