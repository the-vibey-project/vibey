# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey queue`, `ultra`, `budget`, `abandon` and `ledger search` over the in-memory app,
with no server (#443). The integration tests beside this file hold them to PostgreSQL."""

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import typer

from tests.cli.ops_support import invoke, seed_ledger_project
from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.cli.engine.services.json_doctor_output import JsonDoctorOutput
from vibey.cli.engine.services.ultra_command import UltraCommand
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.ultra import Ultra


def _request(
    project_id: UUID, subject: str, *, depends_on: tuple[UUID, ...] = ()
) -> EnqueueRequest:
    return EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key=subject,
        depends_on=depends_on,
    )


def _project(app: InMemoryApp, repo: Path, *jobs: str) -> tuple[UUID, list[UUID]]:
    async def create() -> tuple[UUID, list[UUID]]:
        async with app.open_app() as resources:
            (repo / "vibey.toml").write_text("")
            project = await resources.projects.create(
                "p", repo, max_cycles=3, config={"project": {"name": "p"}}
            )
            ids = [
                (await resources.jobs.enqueue(_request(project.project_id, subject))).id
                for subject in jobs
            ]
            return project.project_id, ids

    return asyncio.run(create())


def _ok(app: InMemoryApp, *args: str) -> str:
    result = invoke(app, list(args))
    assert result.exit_code == 0, result.output
    return result.stdout


@pytest.mark.parametrize(
    "args",
    [
        ["queue", "list"],
        ["ultra", "status"],
        ["budget", "show"],
        ["ledger", "search"],
    ],
)
def test_with_no_project_or_an_unknown_one_a_command_exits_1(
    args: list[str], tmp_path: Path
) -> None:
    app = InMemoryApp()
    result = invoke(app, args)
    assert result.exit_code == 1 and "no projects found" in result.output

    pid, _ = _project(app, tmp_path)
    unknown = str(uuid4())
    named = [*args, unknown]
    result = invoke(app, named)

    assert result.exit_code == 1 and "unknown project" in result.output
    _ok(app, *args, str(pid))


def test_the_queue_is_listed_reordered_and_reaped(tmp_path: Path) -> None:
    app = InMemoryApp()
    assert "bump" in _ok(app, "queue")
    pid, (first, second) = _project(app, tmp_path, "a", "b")

    assert str(second) in _ok(app, "queue", "bump", str(second))
    assert json.loads(_ok(app, "queue", "bump", str(second), "--json"))
    assert str(second) in _ok(app, "queue", "list")
    assert len(json.loads(_ok(app, "queue", "list", "--json"))["jobs"]) == 2
    assert str(second) in _ok(app, "queue", "unbump", str(second), "--project", str(pid))
    assert json.loads(_ok(app, "queue", "unbump", str(first), "--json"))

    async def claim() -> None:
        async with app.open_app() as resources:
            await resources.jobs.claim(pid, owner="w", lease=timedelta(seconds=-1))

    asyncio.run(claim())
    assert "nothing was changed" in _ok(app, "queue", "reap", "--dry-run")
    assert json.loads(_ok(app, "queue", "reap", "--json"))["ok"] is True
    assert "reaped" in _ok(app, "queue", "reap")


def test_the_budget_is_shown_set_and_cleared(tmp_path: Path) -> None:
    app = InMemoryApp()
    assert "no projects yet" in _ok(app, "budget", "show", "--all")
    pid, _ = _project(app, tmp_path)

    assert "p" in _ok(app, "budget")
    _ok(app, "budget", "set", "--max-cycle-dollars", "5", "--max-cycle-turns", "9")
    shown = json.loads(_ok(app, "budget", "show", "--json"))
    assert shown["project_id"] == str(pid)
    _ok(app, "budget", "set", "--max-cycle-dollars", "6", "--by", "tool")
    assert "changes in all" in _ok(app, "budget", "show")
    assert len(json.loads(_ok(app, "budget", "show", "--all", "--json"))) == 1
    assert "p" in _ok(app, "budget", "show", "--all")
    _ok(app, "budget", "clear", "--dollars")
    _ok(app, "budget", "clear", "--all")

    assert invoke(app, ["budget", "show", str(pid), "--all"]).exit_code == 2
    assert invoke(app, ["budget", "set"]).exit_code == 2
    assert invoke(app, ["budget", "clear"]).exit_code == 2


def test_an_abandonment_is_previewed_done_and_then_a_no_op(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid, _ = _project(app, tmp_path, "a")
    args = ["abandon", str(pid), "--reason", "superseded"]

    assert "Dry run" in _ok(app, *args, "--dry-run")
    assert "Abandoned" in _ok(app, *args)
    assert "already abandoned" in _ok(app, *args)
    assert "nothing would change" in _ok(app, *args, "--dry-run")
    assert json.loads(_ok(app, *args, "--json"))["already_abandoned"] is True
    result = invoke(app, ["abandon", str(uuid4()), "--reason", "x"])
    assert result.exit_code == 1 and "unknown project" in result.output
    assert invoke(app, ["abandon", str(pid), "--reason", " "]).exit_code == 2


def test_an_ultra_run_is_started_shown_and_stopped(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid, _ = _project(app, tmp_path)

    assert "ULTRA: running" in _ok(app, "ultra", "start")
    assert "No dollar cap and no declaration" in _ok(app, "ultra", "status", str(pid))
    assert json.loads(_ok(app, "ultra", "status", "--json"))["active"] is True
    assert "ULTRA: stopped" in _ok(app, "ultra", "stop")
    _ok(app, "budget", "set", "--max-cycle-dollars", "5")
    assert "$5.00" in _ok(app, "ultra", "status")


class _Terminal:
    def __init__(self, *, typed: str, confirmed: bool) -> None:
        self.typed, self.confirmed = typed, confirmed
        self.cleared = 0

    def command(self, app: InMemoryApp) -> UltraCommand:
        return UltraCommand(
            open_app=app.open_app,
            interactive=lambda: True,
            prompt=lambda _: self.typed,
            confirm=lambda _: self.confirmed,
            clear=self._clear,
        )

    def _clear(self) -> None:
        self.cleared += 1


async def test_no_cap_is_declared_only_through_the_whole_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app, toml = InMemoryApp(), tmp_path / "vibey.toml"
    async with app.open_app() as resources:
        await resources.projects.create("p", tmp_path, max_cycles=3, config={})

    with pytest.raises(typer.Exit):
        await _Terminal(typed="no", confirmed=True).command(app).no_cap(None, by=None, toml=toml)
    kept = _Terminal(typed=Ultra.NO_CAP_PHRASE, confirmed=False)
    await kept.command(app).no_cap(None, by=None, toml=toml)
    assert "Kept the cap" in capsys.readouterr().out and kept.cleared == 1

    declared = _Terminal(typed=Ultra.NO_CAP_PHRASE, confirmed=True)
    await declared.command(app).no_cap(None, by="me", toml=toml)
    assert "ultra_no_cap = true" in toml.read_text()
    assert "UNLIMITED SPEND declared" in capsys.readouterr().out

    await declared.command(app).keep_cap(None, by=None, toml=toml)
    assert "ultra_no_cap = false" in toml.read_text()
    await declared.command(app).keep_cap(None, by=None, toml=tmp_path / "absent.toml")
    assert not (tmp_path / "absent.toml").exists()


def test_no_cap_is_refused_off_a_terminal(tmp_path: Path) -> None:
    app = InMemoryApp()
    _project(app, tmp_path)

    result = invoke(app, ["budget", "no-cap", "--toml", str(tmp_path / "vibey.toml")])

    assert result.exit_code == 2 and "only interactively" in result.output
    _ok(app, "budget", "cap", "--toml", str(tmp_path / "vibey.toml"))


async def test_the_measured_rate_is_said_when_there_is_one(tmp_path: Path) -> None:
    app = InMemoryApp()
    async with app.open_app() as resources:
        project = await resources.projects.create("p", tmp_path, max_cycles=3, config={})
        status = await resources.ultra.status(project.project_id)

    assert UltraCommand.rate(status).startswith("unknown")
    assert UltraCommand.rate(replace(status, rate_per_hour=2.5)) == "$2.50/h"


def test_the_ledger_is_searched_by_every_criterion(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = asyncio.run(seed_ledger_project(app, tmp_path))

    assert _ok(app, "ledger", "search")
    assert json.loads(_ok(app, "ledger", "search", "--json", "--kind", "nonsense.kind"))
    _ok(
        app,
        "ledger",
        "search",
        str(pid),
        "--since",
        "2000-01-01T00:00:00",
        "--until",
        "2999-01-01T00:00:00+00:00",
    )
    assert _ok(app, "ledger", "search", "--all-projects")
    assert invoke(app, ["ledger", "search", str(pid), "--all-projects"]).exit_code == 2
    assert invoke(app, ["ledger", "search", "--since", "yesterday-ish"]).exit_code == 2
    assert invoke(app, ["ledger", "search", "--digest", "zz"]).exit_code == 2


def test_every_budget_is_listed_apart(tmp_path: Path) -> None:
    app = InMemoryApp()
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        _project(app, tmp_path / name)

    assert "\n\n" in _ok(app, "budget", "show", "--all")


def test_the_queue_marks_running_work_and_what_a_bump_pulled_in(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid, (needed,) = _project(app, tmp_path, "a")

    async def claim_then_depend() -> UUID:
        async with app.open_app() as resources:
            await resources.jobs.claim(pid, owner="w", lease=timedelta(seconds=30))
            first = await resources.jobs.enqueue(_request(pid, "b"))
            return (await resources.jobs.enqueue(_request(pid, "c", depends_on=(first.id,)))).id

    target = asyncio.run(claim_then_depend())
    _ok(app, "queue", "bump", str(target))
    listed = _ok(app, "queue", "list")

    assert "running" in listed and "pulled in as a bumped job's dependency" in listed
    assert str(needed) in listed


def test_an_unknown_project_has_no_ledger_to_export(tmp_path: Path) -> None:
    result = invoke(InMemoryApp(), ["ledger", "export", str(uuid4()), "--out", str(tmp_path / "x")])

    assert result.exit_code == 1 and "unknown project" in result.output


@pytest.mark.parametrize("cluster", [False, True])
def test_the_doctor_document_says_which_mode_it_ran_in(
    cluster: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    out = JsonDoctorOutput(cluster=cluster)
    out.postgres_detail("already in the postgresql entry")
    out.cluster_check("PASS", "operator", "reachable")
    out.finish(True)

    document = json.loads(capsys.readouterr().out)
    assert [check["name"] for check in document["checks"]] == ["operator"]
    assert document["mode"] == ("cluster" if cluster else "local")
    assert ("engines" in document) is not cluster
