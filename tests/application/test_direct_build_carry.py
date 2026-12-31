# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a direct build must not lose: its request across cycles, and its task at review."""

from dataclasses import replace

from tests.application.test_review_triage_handler import (
    _handler,
    _ledger,
    _make_event,
    _make_job,
    _make_spec,
    _specs,
)
from tests.fakes.queue import FakeJobRepository
from vibey.application.engine.services.build_verify_handler import BuildVerifyHandler
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.event_kind import EventKind

FINDING = _make_event(
    EventKind.FINDING_RAISED, {"finding_id": "f-1", "text": "Trim the note title on save."}
)


async def test_the_fast_loop_back_keeps_the_request_and_adds_what_review_found() -> None:
    entry = replace(
        _make_job(kind="build.decompose"),
        payload={"direct": DirectBuild(checks=("make check",), findings=("older",)).to_payload()},
    )
    jobs = FakeJobRepository([entry])

    await _handler(_ledger((FINDING,)), await _specs(_make_spec()), jobs).handle(_make_job())

    (plan,) = [r for r, _ in jobs.rows() if r.kind == "build.plan"]
    direct = DirectBuild.from_payload(plan.payload["direct"])
    assert direct.checks == ("make check",)
    assert direct.findings == ("REVIEW found: Trim the note title on save.",)


async def test_a_planned_project_loops_back_with_no_request() -> None:
    jobs = FakeJobRepository([_make_job(kind="build.decompose")])

    await _handler(_ledger((FINDING,)), await _specs(_make_spec()), jobs).handle(_make_job())

    (plan,) = [r for r, _ in jobs.rows() if r.kind == "build.plan"]
    assert plan.payload == {}


def test_the_reviewer_is_told_the_task_and_to_distrust_a_check_vibey_chose() -> None:
    prompt = BuildVerifyHandler._render_review_prompt(
        "task",
        ("AC-1",),
        "diff",
        brief=BuildVerifyHandler._task_brief(_make_spec(), ("AC-1",), True),
    )

    assert "Notes app" in prompt and "saved" in prompt
    assert "not given by a person" in prompt


def test_the_reviewer_hears_nothing_extra_without_a_spec() -> None:
    assert BuildVerifyHandler._task_brief(None, ("AC-1",), False) == ""
