# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey design skip`: a project already in DESIGN goes straight to BUILD."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from tests.cli.ops_support import invoke
from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance


def _new(app: InMemoryApp, repo: Path, *args: str) -> UUID:
    result = invoke(app, ["new", "w", "--repo", str(repo), "--ignore-sabbath", *args])
    assert result.exit_code == 0, result.output
    return UUID(result.stdout.splitlines()[0].removeprefix("project "))


def _skip(app: InMemoryApp, pid: UUID, *args: str):  # type: ignore[no-untyped-def]
    return invoke(app, ["design", "skip", str(pid), "--ignore-sabbath", *args])


def _record(app: InMemoryApp, pid: UUID, kind: EventKind, payload: dict[str, object]) -> None:
    async def append() -> None:
        async with app.open_app() as resources:
            await resources.design_ledger.append(
                pid,
                1,
                None,
                None,
                DesignEvent(
                    kind=kind,
                    provenance=Provenance.TRUSTED,
                    produced_at=datetime.now(UTC),
                    payload=payload,
                ),
            )

    asyncio.run(append())


def _state(app: InMemoryApp, pid: UUID) -> tuple[Phase, list[tuple[str, str]]]:
    async def read() -> tuple[Phase, list[tuple[str, str]]]:
        async with app.open_app() as resources:
            project = await resources.projects.get(pid)
            assert project is not None
            jobs = [
                job
                for kind in ("design.interview", "build.decompose")
                for job in await resources.jobs.list_for_cycle(pid, cycle=1, kind=kind)
            ]
            return project.phase, [(job.kind, str(job.state.value)) for job in jobs]

    return asyncio.run(read())


def _claim(app: InMemoryApp, pid: UUID) -> JobRecord:
    async def claim() -> JobRecord:
        async with app.open_app() as resources:
            job = await resources.jobs.claim(pid, owner="w", lease=timedelta(seconds=30))
            assert job is not None
            return job

    return asyncio.run(claim())


def test_the_interview_is_skipped_and_what_was_answered_is_kept(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path, "--intake", "Add a flag")
    _record(app, pid, EventKind.QUESTION_ASKED, {"item_id": "q-1", "text": "Which name?"})
    _record(app, pid, EventKind.ANSWER_GIVEN, {"item_id": "q-1", "answer": "--json"})
    _record(app, pid, EventKind.TRANSCRIPT_RECORDED, {"text": "model chatter"})

    result = _skip(app, pid, "--check", "make test")

    assert result.exit_code == 0, result.output
    assert "design skipped; entered build" in result.stdout and "make test" in result.stdout
    phase, jobs = _state(app, pid)
    assert phase is Phase.BUILD
    assert ("design.interview", "cancelled") in jobs and ("build.decompose", "ready") in jobs
    entry = _claim(app, pid)
    assert entry.payload["direct"]["checks"] == ["make test"]

    async def objective() -> str:
        async with app.open_app() as resources:
            spec = await resources.design_specs.load(pid, 1)
            assert spec is not None
            return spec.objective

    said = asyncio.run(objective())
    assert "Add a flag" in said and "Which name? --json" in said and "chatter" not in said


def test_a_dry_run_changes_nothing(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path, "--intake", "Add a flag")

    result = _skip(app, pid, "--dry-run")

    assert result.exit_code == 0, result.output
    assert "nothing changed" in result.stdout and "Add a flag" in result.stdout
    assert _state(app, pid) == (Phase.DESIGN, [("design.interview", "ready")])


def test_a_plan_needs_no_intake(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path)
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {"items": [{"item_id": "a", "title": "a", "verification": {"commands": ["make"]}}]}
        )
    )

    result = _skip(app, pid, "--plan", str(plan))

    assert result.exit_code == 0, result.output
    assert _state(app, pid)[0] is Phase.BUILD


def test_refusals(tmp_path: Path) -> None:
    app = InMemoryApp()
    bare = _new(app, tmp_path)

    no_task = _skip(app, bare)
    both = _skip(app, bare, "--plan", "p.json", "--check", "make")
    unknown = _skip(app, uuid4())

    assert no_task.exit_code != 0 and "no intake" in no_task.output
    assert both.exit_code == 2 and "--plan" in both.output
    assert unknown.exit_code != 0 and "unknown project" in unknown.output


def test_a_second_skip_is_refused(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path, "--intake", "Add a flag")
    assert _skip(app, pid).exit_code == 0

    again = _skip(app, pid)

    assert again.exit_code != 0 and "build" in again.output


def test_a_running_design_job_is_left_alone(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path, "--intake", "Add a flag")
    _claim(app, pid)

    result = _skip(app, pid)

    assert result.exit_code != 0 and "vibey recover" in result.output, result.output
    assert _state(app, pid)[0] is Phase.DESIGN


def test_a_plan_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _new(app, tmp_path, "--intake", "Add a flag")
    plan = tmp_path / "plan.json"
    plan.write_text("not json")

    result = _skip(app, pid, "--plan", str(plan))

    assert result.exit_code != 0 and _state(app, pid)[0] is Phase.DESIGN, result.output
    assert "Traceback" not in result.output
