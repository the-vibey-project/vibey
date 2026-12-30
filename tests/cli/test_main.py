# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import json
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.invalid_answer import InvalidAnswer
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.engine.services.engine_verbosity import EngineVerbosity

# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


async def _project(app: InMemoryApp, repo: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create("demo", repo, max_cycles=1, config={})
        return project.project_id


async def _jobs(app: InMemoryApp, project_id: UUID) -> list[JobRecord]:
    async with app.open_app() as resources:
        project = await resources.projects.get(project_id)
        assert project is not None
        return list(
            await resources.jobs.list_for_cycle(
                project_id, cycle=project.cycle, kind="design.interview"
            )
        )


@pytest.mark.parametrize("flag", ["--version", "-v"])
def test_version_and_dash_v_print_the_engine_version(flag: str) -> None:
    result = runner.invoke(Main.app, [flag])

    assert result.exit_code == 0
    assert result.stdout.splitlines() == [f"vibey-engine {VibeyVersion.CURRENT}"]


def test_dash_v_with_a_subcommand_prints_the_version_and_stops() -> None:
    """`-v` is eager like `--version`: it answers before the subcommand is parsed or run."""
    result = runner.invoke(Main.app, ["-v", "status", "--help"])

    assert result.exit_code == 0
    assert result.stdout.splitlines() == [f"vibey-engine {VibeyVersion.CURRENT}"]


@pytest.mark.parametrize(
    ("argv", "level_args"),
    [(["-d"], 1), (["-dd"], 2), (["-ddd"], 3), (["--verbose", "--verbose"], 2)],
)
def test_dash_d_counts_like_the_old_verbose(
    argv: list[str], level_args: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[int] = []
    real = EngineVerbosity.resolve_log_plan

    def spy(*, verbose: int, quiet: bool, log_level: str | None) -> object:
        seen.append(verbose)
        return real(verbose=verbose, quiet=quiet, log_level=log_level)

    monkeypatch.setenv("VIBEY_LLM_WIRE_LOG", "x")

    result = runner.invoke(Main.app, [*argv, "sabbath"], obj=CliComposition(log_plan=spy))

    assert seen == [level_args], result.output


def test_no_args_shows_help() -> None:
    result = runner.invoke(Main.app, [])

    assert "vibey" in result.stdout


def test_cli_commands_are_exposed() -> None:
    result = runner.invoke(Main.app, ["--help"])
    assert result.exit_code == 0
    assert "new" in result.stdout
    assert "design" in result.stdout
    assert "answer" in result.stdout
    assert "work" in result.stdout
    assert "watch" in result.stdout
    assert "status" in result.stdout
    assert "engines" in result.stdout
    assert "cost" in result.stdout
    assert "ledger" in result.stdout
    assert "deploy" in result.stdout


def test_design_command_enqueues_interview(tmp_path: Path) -> None:
    app = InMemoryApp()
    project_id = asyncio.run(_project(app, tmp_path))

    result = runner.invoke(Main.app, ["design", "resume", str(project_id)], obj=app.composition())

    assert result.exit_code == 0, result.output
    (job,) = asyncio.run(_jobs(app, project_id))
    assert f"design job {job.id}" in result.stdout


def test_work_command_runs_one_queue_item(tmp_path: Path) -> None:
    app = InMemoryApp()
    project_id = asyncio.run(_project(app, tmp_path))
    runner.invoke(Main.app, ["design", "resume", str(project_id)], obj=app.composition())
    (queued,) = asyncio.run(_jobs(app, project_id))

    result = runner.invoke(
        Main.app,
        ["work", str(project_id), "--provider", "scripted", "--ignore-sabbath"],
        obj=app.composition(),
    )

    assert result.exit_code == 0, result.output
    assert "processed one job" in result.stdout
    states = {job.id: job.state for job in asyncio.run(_jobs(app, project_id))}
    assert states[queued.id] != queued.state


def test_load_spec_json(tmp_path: Path) -> None:
    path = tmp_path / "spec.json"
    path.write_text(
        json.dumps(
            {
                "objective": "Ship",
                "constraints": [{"text": "Offline", "kind": "hard"}],
                "non_goals": ["Cloud"],
                "criteria": [
                    {
                        "criterion_id": "AC-1",
                        "given": "input",
                        "when": "run",
                        "then": "output",
                        "fit": "test passes",
                    }
                ],
                "nfrs": [],
                "walking_skeleton": "one path",
            }
        )
    )
    spec = Main._load_spec(path)
    assert spec.is_buildable() == ()
    assert spec.hard_constraints() == ("Offline",)


def test_load_spec_json_keeps_the_research_gaps_it_was_given(tmp_path: Path) -> None:
    """An edited spec that is imported must still say what was not researched."""
    path = tmp_path / "spec.json"
    criterion = {"criterion_id": "AC-1", "given": "g", "when": "w", "then": "t", "fit": "f"}
    path.write_text(
        json.dumps(
            {
                "objective": "Ship",
                "criteria": [criterion],
                "walking_skeleton": "one path",
                "research_gaps": [{"topic": "prior-art", "reason": "no web access"}],
            }
        )
    )
    spec = Main._load_spec(path)
    assert [gap.statement() for gap in spec.research_gaps] == [
        "prior-art: not researched. no web access"
    ]

    path.write_text(
        json.dumps({"objective": "Ship", "criteria": [criterion], "walking_skeleton": "one"})
    )
    assert Main._load_spec(path).research_gaps == ()


def test_load_spec_json_refuses_a_research_gap_that_gives_no_reason(tmp_path: Path) -> None:
    path = tmp_path / "spec.json"
    path.write_text(
        json.dumps(
            {
                "objective": "Ship",
                "criteria": [
                    {"criterion_id": "AC-1", "given": "g", "when": "w", "then": "t", "fit": "f"}
                ],
                "walking_skeleton": "one path",
                "research_gaps": [{"topic": "prior-art", "reason": " "}],
            }
        )
    )
    with pytest.raises(ValueError, match="says why"):
        Main._load_spec(path)


def test_parse_question_answers_builds_the_handler_payload() -> None:
    assert Main._parse_question_answers(("q-1=Ship it", "q-2=default=allowed")) == {
        "answers": {"q-1": "Ship it", "q-2": "default=allowed"}
    }


def test_parse_question_answers_rejects_unkeyed_text() -> None:
    """A VibeyError, not a bare ValueError, so the CLI guard can render it as
    a sentence instead of an asyncio traceback."""
    with pytest.raises(InvalidAnswer, match="QUESTION_ID=ANSWER"):
        Main._parse_question_answers(("Ship it",))


@pytest.mark.parametrize(("argv", "quiet"), [(["doctor"], True), (["-d", "doctor"], False)])
def test_doctor_logs_warnings_only_unless_asked_for_more(argv: list[str], quiet: bool) -> None:
    seen: list[bool] = []
    real = EngineVerbosity.resolve_log_plan

    def spy(*, verbose: int, quiet: bool, log_level: str | None) -> object:
        seen.append(quiet)
        return real(verbose=verbose, quiet=quiet, log_level=log_level)

    result = runner.invoke(Main.app, [*argv, "--help"], obj=CliComposition(log_plan=spy))

    assert seen == [quiet], result.output
