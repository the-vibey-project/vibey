# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test run`: the report, the exit codes and the command (issue #462)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner, Result

from tests.fakes.harness_client import ScriptedHarnessClient
from tests.fakes.harness_composition import InMemoryHarnessComposition
from vibey.cli.engine.services.harness_run_command import HarnessRunCommand
from vibey.cli.engine.services.harness_run_report import HarnessRunReport
from vibey.cli.engine.services.interfaces.harness_run_command_interface import (
    HarnessRunCommandInterface,
)
from vibey.cli.engine.services.interfaces.harness_run_report_interface import (
    HarnessRunReportInterface,
)
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})

RUN = UUID("11111111-1111-1111-1111-111111111111")
REPORT = HarnessRunReport()


def _result(**changes: object) -> TestRunResult:
    fields: dict[str, object] = {
        "request_id": UUID(int=1),
        "status": AnswerStatus.EXECUTED,
        "backend": "local",
        "run_id": RUN,
        "key": "abcdef0123456789",
        "outcome": TestOutcome.PASSED,
        "exit_code": 0,
        "flaky": False,
        "flaky_runs": (),
        "recorded_at": datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
        "tested_tree": None,
        "output_tail": "1 passed\n",
        "gate_reports": (),
        "detail": "",
        "log_path": None,
    }
    fields.update(changes)
    return TestRunResult(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("changes", "word"),
    [
        ({}, "executed"),
        ({"status": AnswerStatus.REUSED}, "reused"),
        ({"status": AnswerStatus.PARKED}, "parked"),
        ({"status": AnswerStatus.SATURATED, "outcome": None}, "saturated"),
        ({"status": AnswerStatus.STILL_RUNNING, "outcome": None}, "still running"),
        ({"flaky": True}, "flaky"),
    ],
)
def test_the_first_line_names_backend_run_key_and_status(
    changes: dict[str, object], word: str
) -> None:
    first = REPORT.render(_result(**changes), announcement=None).splitlines()[0]
    assert first == f"vibey test-harness: backend=local run={RUN} key=abcdef012345 {word}"


def test_a_missing_run_and_key_show_as_dashes() -> None:
    result = _result(status=AnswerStatus.SATURATED, outcome=None, run_id=None, key=None)
    assert REPORT.render(result, announcement=None).splitlines()[0] == (
        "vibey test-harness: backend=local run=- key=- saturated"
    )


def test_the_announcement_output_gates_and_detail_follow() -> None:
    gates = (
        GateReport("src/a/*", 100, True, 0, "a table\n"),
        GateReport("src/b/*", 90, False, 2, "b table\n"),
    )
    lines = REPORT.render(
        _result(gate_reports=gates, detail="note"), announcement="using local"
    ).splitlines()
    assert lines[1:] == [
        "using local",
        "1 passed",
        "gate src/a/* >= 100%: passed",
        "a table",
        "gate src/b/* >= 90%: FAILED (exit 2)",
        "b table",
        "note",
    ]


def test_a_gate_that_said_nothing_is_one_line() -> None:
    gates = (GateReport("src/a/*", 100, True, 0, ""),)
    lines = REPORT.render(_result(gate_reports=gates, output_tail=""), announcement=None)
    assert lines.splitlines()[1:] == ["gate src/a/* >= 100%: passed"]


def test_an_empty_tail_is_left_out_and_the_full_log_replaces_it() -> None:
    assert len(REPORT.render(_result(output_tail=""), announcement=None).splitlines()) == 1
    text = REPORT.render(_result(), announcement=None, full_log="everything\n")
    assert text.splitlines()[1:] == ["everything"]


@pytest.mark.parametrize(
    "result",
    [
        _result(status=AnswerStatus.PARKED, outcome=None),
        _result(outcome=TestOutcome.TIMED_OUT, exit_code=None),
    ],
)
def test_a_parked_or_dead_lettered_run_says_how_to_requeue(result: TestRunResult) -> None:
    text = REPORT.render(result, announcement=None)
    outcome = result.outcome.value if result.outcome else "parked"
    assert (
        f'dead-lettered: {outcome} — see "vibey test dead-letters"; requeue with '
        f'"vibey test requeue {RUN}"'
    ) in text.splitlines()


def test_a_reused_run_says_when_it_was_recorded() -> None:
    text = REPORT.render(_result(status=AnswerStatus.REUSED), announcement=None)
    assert "(recorded 2026-01-02T03:04:00+00:00; add --fresh to run it again)" in (
        text.splitlines()
    )


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"status": AnswerStatus.SATURATED, "outcome": None}, 75),
        ({"status": AnswerStatus.STILL_RUNNING, "outcome": None}, 75),
        ({"status": AnswerStatus.PARKED, "outcome": None}, 3),
        ({"outcome": TestOutcome.CRASHED, "exit_code": 139}, 3),
        ({}, 0),
        ({"outcome": TestOutcome.FAILED, "exit_code": 5}, 5),
        ({"outcome": TestOutcome.FAILED, "exit_code": 0}, 1),
        ({"outcome": TestOutcome.FAILED, "exit_code": None}, 1),
        ({"outcome": TestOutcome.ABANDONED, "exit_code": None}, 1),
    ],
)
def test_the_exit_code_says_what_happened(changes: dict[str, object], code: int) -> None:
    assert REPORT.exit_code(_result(**changes)) == code


class _Factory:
    """Records how the command composed the harness."""

    def __init__(self, composition: InMemoryHarnessComposition) -> None:
        self.composition = composition
        self.calls: list[tuple[VibeyConfig | None, dict[str, str], Path | None]] = []

    def __call__(
        self,
        config: VibeyConfig | None,
        environ: dict[str, str],
        *,
        config_path: Path | None = None,
    ) -> InMemoryHarnessComposition:
        self.calls.append((config, dict(environ), config_path))
        return self.composition


def _command(factory: _Factory, environ: dict[str, str] | None = None) -> HarnessRunCommand:
    return HarnessRunCommand(composition_factory=factory, environ=environ or {})


def _invoke(command: HarnessRunCommand, *args: str) -> Result:
    return runner.invoke(HarnessRunCommand.test_app, ["run", *args], obj=command)


def test_the_arguments_after_the_separator_go_to_pytest(tmp_path: Path) -> None:
    client = ScriptedHarnessClient()
    factory = _Factory(InMemoryHarnessComposition(client=client))
    command = _command(factory)
    result = runner.invoke(
        HarnessRunCommand.test_app,
        ["run", "--gate", "src/a/*=90", "--cwd", str(tmp_path), "--", "-q", "-k", "x", "--fresh"],
        obj=command,
    )
    assert result.exit_code == 0, result.output
    assert client.requests[0]["argv"] == ("-q", "-k", "x", "--fresh")
    assert client.requests[0]["gates"] == (CoverageGate("src/a/*", 90),)
    assert client.requests[0]["cwd"] == tmp_path.resolve()
    assert client.requests[0]["fresh"] is False
    assert client.requests[0]["grant"] is False
    assert result.output.startswith("vibey test-harness: backend=memory run=")


def test_backend_wait_and_fresh_are_said_to_the_harness() -> None:
    client = ScriptedHarnessClient()
    factory = _Factory(InMemoryHarnessComposition(client=client))
    command = _command(factory, {"KEEP": "1"})
    result = _invoke(command, "--backend", "local", "--wait-seconds", "7", "--fresh")
    assert result.exit_code == 0, result.output
    environ = factory.calls[0][1]
    assert environ == {
        "KEEP": "1",
        "VIBEY_HARNESS_BACKEND": "local",
        "VIBEY_HARNESS_WAIT_SECONDS": "7",
    }
    assert client.requests[0]["environ"] == environ
    assert client.requests[0]["fresh"] is True


def test_fresh_can_come_from_the_environment() -> None:
    client = ScriptedHarnessClient()
    command = _command(
        _Factory(InMemoryHarnessComposition(client=client)), {"VIBEY_HARNESS_FRESH": "1"}
    )
    assert _invoke(command).exit_code == 0
    assert client.requests[0]["fresh"] is True


def test_a_bad_gate_exits_with_usage() -> None:
    client = ScriptedHarnessClient()
    command = _command(_Factory(InMemoryHarnessComposition(client=client)))
    result = _invoke(command, "--gate", "nonsense")
    assert result.exit_code == 2
    assert "a gate is INCLUDE=MIN" in result.output
    assert client.requests == []


def test_a_harness_that_is_not_configured_exits_with_usage() -> None:
    composition = InMemoryHarnessComposition(fail_client=TestHarnessNotConfigured("no broker"))
    command = _command(_Factory(composition))
    result = _invoke(command)
    assert result.exit_code == 2
    assert "no broker" in result.output


def test_full_output_prints_the_whole_log(tmp_path: Path) -> None:
    log = tmp_path / "run.log"
    log.write_bytes(b"first line\n\xff tail\n")
    client = ScriptedHarnessClient([_result(log_path=str(log)), _result(log_path=str(log))])
    command = _command(_Factory(InMemoryHarnessComposition(client=client)))
    assert "first line" in _invoke(command, "--full-output").output
    assert "first line" not in _invoke(command).output


def test_full_output_keeps_the_tail_when_the_log_is_gone(tmp_path: Path) -> None:
    client = ScriptedHarnessClient([_result(log_path=str(tmp_path / "gone.log")), _result()])
    command = _command(_Factory(InMemoryHarnessComposition(client=client)))
    for _ in range(2):
        assert "1 passed" in _invoke(command, "--full-output").output


def test_the_config_file_is_loaded_and_passed_on(tmp_path: Path) -> None:
    path = tmp_path / "other.toml"
    path.write_text('[project]\nname = "scratch"\n')
    factory = _Factory(InMemoryHarnessComposition())
    command = _command(factory)
    assert _invoke(command, "--config", str(path)).exit_code == 0
    config, _, config_path = factory.calls[0]
    assert config is not None and config.project.name == "scratch"
    assert config_path == path


def test_without_a_config_file_the_environment_alone_configures(tmp_path: Path) -> None:
    factory = _Factory(InMemoryHarnessComposition())
    command = HarnessRunCommand(
        composition_factory=factory, environ={}, default_config=tmp_path / "vibey.toml"
    )
    assert _invoke(command).exit_code == 0
    (tmp_path / "vibey.toml").write_text('[project]\nname = "here"\n')
    assert _invoke(command).exit_code == 0
    assert factory.calls[0][0] is None and factory.calls[0][2] is None
    assert factory.calls[1][2] == tmp_path / "vibey.toml"


def test_the_report_and_the_command_satisfy_their_interfaces() -> None:
    assert isinstance(REPORT, HarnessRunReportInterface)
    assert isinstance(HarnessRunCommand(), HarnessRunCommandInterface)


def test_without_an_injected_command_the_shared_one_runs() -> None:
    assert HarnessRunCommand.shared() is HarnessRunCommand.shared()
    result = runner.invoke(HarnessRunCommand.test_app, ["run", "--gate", "nonsense"])
    assert result.exit_code == 2
