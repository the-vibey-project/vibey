# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replay cases for the visual stage's prompt, preview, review and regenerate jobs: a job
delivered twice leaves the world as one delivery did -- the same prompt file, preview,
decision, ledger event, phase move and queued jobs, never a second of any."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from tests.application.fakes import FakeJobRepository
from tests.application.replay.harness import (
    ReplayCase,
    ReplayRig,
    assert_replay_is_idempotent,
    jobs_content,
)
from tests.application.test_media_review_handlers import ASSET, Projects, Rig, decide, rig
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.domain.engine.models.asset_decision import AssetDecision


def _snapshot(r: Rig, delivered):  # type: ignore[no-untyped-def]
    projects = r.w.projects
    assert isinstance(projects, Projects)
    return {
        "prompts": {str(k): v for k, v in sorted(r.w.prompts.texts.items(), key=str)},
        "decisions": {str(k): v.to_data() for k, v in sorted(r.reviews.decisions.items(), key=str)},
        "previews": dict(sorted(r.reviews.previews.items())),
        "review": r.reviews.review,
        "ledger": [(e.kind.value, dict(e.payload)) for e in r.ledger.events],
        "phase": (projects.phase.value, projects.cycle),
        "transitions": [dict(t) for t in projects.transitions],
        "jobs": jobs_content(r.w.jobs, delivered),
    }


def _case(
    make: Callable[[Rig], JobRecord],
    handler: Callable[[Rig], JobHandlerInterface],
    prepare: Callable[[Rig], None] | None = None,
) -> Callable[[Path], ReplayRig]:
    def build(scratch: Path) -> ReplayRig:
        r = rig()
        if prepare is not None:
            prepare(r)
        job = make(r)
        r.w = replace(r.w, jobs=FakeJobRepository([job]))
        return ReplayRig(
            handler=handler(r),
            job=job,
            jobs=r.w.jobs,
            redeliver=lambda: handler(r),
            snapshot=lambda: _snapshot(r, job.id),
        )

    return build


def _regenerate_prepared(r: Rig) -> None:
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "redder")


def _accept_everything(r: Rig) -> None:
    r.answer({"accept_all": True})


def _reject_direction(r: Rig) -> None:
    r.answer({"direction": "reject", "feedback": "wrong brand"})


# The census reads `kind="..."` of each ReplayCase( inside CASES by AST: a string literal, in
# the tuple the parametrized test runs.
CASES = (
    ReplayCase(
        name="a prompt is recorded once and generation queued once",
        kind="media_prompt",
        build=_case(lambda r: r.job(MediaHandler.PROMPT_KIND), lambda r: r.prompt()),
    ),
    ReplayCase(
        name="a preview and the gallery are written once and the review queued once",
        kind="media_preview",
        build=_case(lambda r: r.job(MediaHandler.PREVIEW_KIND), lambda r: r.preview()),
    ),
    ReplayCase(
        name="an answered review decides each asset once",
        kind="media_review",
        build=_case(lambda r: r.review_job(), lambda r: r.review(), _accept_everything),
    ),
    ReplayCase(
        name="a rejected direction moves the project once and writes one ledger event",
        kind="media_review",
        build=_case(lambda r: r.review_job(), lambda r: r.review(), _reject_direction),
    ),
    ReplayCase(
        name="a regeneration queues the next revision once",
        kind="media_regenerate",
        build=_case(
            lambda r: r.job(MediaHandler.REGENERATE_KIND),
            lambda r: r.regenerate(),
            _regenerate_prepared,
        ),
    ),
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.kind}: {case.name}")
async def test_a_redelivered_visual_review_job_leaves_what_one_delivery_left(
    case: ReplayCase, tmp_path: Path
) -> None:
    await assert_replay_is_idempotent(case, tmp_path)
