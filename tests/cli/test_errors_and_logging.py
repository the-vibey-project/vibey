# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Operator-facing failure output, and the logging the flags configure."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.errors import Errors
from vibey.domain.engine.models.budget_exceeded import BudgetExceeded
from vibey.domain.engine.models.escalation_exhausted import EscalationExhausted
from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.handoff_rejected import HandoffRejected
from vibey.domain.engine.models.invalid_phase_error import InvalidPhaseError
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.engine_verbosity import EngineVerbosity
from vibey.infrastructure.engine.services.engine_logging import EngineLogging
from vibey.infrastructure.engine.services.null_app_logger import NullAppLogger
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger

# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


def test_known_error_renders_as_a_sentence_not_a_traceback() -> None:
    message = Errors.render(UnknownProject("unknown project 123"))
    assert message.startswith("Error: unknown project 123")
    assert "Traceback" not in message


def test_errors_with_a_known_remedy_say_what_to_try_next() -> None:
    assert "vibey engines" in Errors.render(NoEligibleEngine("nothing eligible"))
    assert "vibey answer" in Errors.render(BudgetExceeded("over cap"))


def test_gate_hints_say_how_to_find_the_gate_and_how_to_answer_it() -> None:
    """A parked gate is only actionable if the operator can find its id, so the hint
    names the command that lists open gates -- not a SQL query against `human_gate`."""
    refused = GateResult(ok=False, mode=GateMode.STRICT, attempts=2, violations=(), rules_run=())
    for exc in (BudgetExceeded("over cap"), EscalationExhausted(3), HandoffRejected(refused)):
        message = Errors.render(exc)
        assert "vibey answer" in message
        assert "vibey gates" in message
        assert "human_gate" not in message
        assert "SELECT" not in message


def test_no_hint_names_a_command_that_does_not_exist() -> None:
    """The bug this guards: three hints told the operator to run `vibey gates`,
    and `vibey gates` has never existed -- so the one instruction the operator
    was given was the one thing that could not work."""
    registered = {command.name for command in Main.app.registered_commands}
    registered |= {group.name for group in Main.app.registered_groups}
    for error, hint in Errors._NEXT_STEP.items():
        for name in re.findall(r"`vibey ([a-z-]+)", hint):
            assert name in registered, f"{error.__name__} hint names `vibey {name}`"


def test_errors_without_an_honest_remedy_suggest_nothing() -> None:
    """Inventing a remedy that does not work is worse than staying quiet."""
    message = Errors.render(InvalidPhaseError("bad state"))
    assert message.splitlines()[0] == "Error: bad state"


def test_guard_converts_a_vibey_error_into_an_exit_code() -> None:
    with pytest.raises(typer.Exit) as excinfo, Errors.guard():
        raise UnknownProject("nope")
    assert excinfo.value.exit_code == Errors.EXIT_BLOCKED


def test_guard_lets_unknown_errors_keep_their_traceback() -> None:
    """Swallowing an error we do not understand trades a confusing message for
    a silent one."""
    with pytest.raises(RuntimeError, match="something else"), Errors.guard():
        raise RuntimeError("something else")


def test_guard_treats_ctrl_c_as_a_decision_not_a_failure() -> None:
    with pytest.raises(typer.Exit) as excinfo, Errors.guard():
        raise KeyboardInterrupt
    assert excinfo.value.exit_code == 130


# --- flags -------------------------------------------------------------------


def test_verbosity_flags_are_advertised() -> None:
    result = runner.invoke(Main.app, ["--help"])
    assert result.exit_code == 0
    for flag in ("-v", "-d", "--version", "--verbose", "--quiet", "--log-level", "--log-file"):
        assert flag in result.output


def test_quiet_and_verbose_together_exit_with_a_usage_error() -> None:
    result = runner.invoke(Main.app, ["-q", "-d", "status", "--help"])
    assert result.exit_code == 2
    assert "mutually exclusive" in result.output


def test_invalid_log_level_is_refused_with_a_message() -> None:
    result = runner.invoke(Main.app, ["--log-level", "LOUD", "status", "--help"])
    assert result.exit_code == 2
    assert "invalid log level" in result.output


# --- transports --------------------------------------------------------------


def test_log_file_receives_redacted_json_lines(tmp_path: Path) -> None:
    log_file = tmp_path / "vibey.jsonl"
    EngineLogging.configure_logging(
        EngineVerbosity.resolve_log_plan(verbose=1), log_file=log_file, human_console=False
    )
    try:
        EngineLogging.get_logger().info(
            "probe.done", api_key="sk-should-not-appear", engine="claudeloop"
        )
    finally:
        logging.getLogger().handlers.clear()

    records = [json.loads(line) for line in log_file.read_text().splitlines() if line.strip()]
    assert records, "expected at least one JSON line"
    record = records[-1]
    assert record["event"] == "probe.done"
    assert record["transport"] == "file"
    assert record["engine"] == "claudeloop"
    # The same redactor the event ledger uses: a secret must not be safe in one
    # sink and leaked in another.
    assert "sk-should-not-appear" not in log_file.read_text()


def test_third_party_loggers_stay_quiet_until_the_net_is_widened(tmp_path: Path) -> None:
    EngineLogging.configure_logging(
        EngineVerbosity.resolve_log_plan(verbose=1), log_file=tmp_path / "a.jsonl"
    )
    assert logging.getLogger("asyncpg").level == logging.WARNING

    EngineLogging.configure_logging(
        EngineVerbosity.resolve_log_plan(verbose=2), log_file=tmp_path / "b.jsonl"
    )
    assert logging.getLogger("asyncpg").level == logging.DEBUG
    logging.getLogger().handlers.clear()


def test_guard_treats_a_closed_pipe_as_success() -> None:
    """`vibey ledger | head` closes the pipe early. That is the reader being
    done, not the command failing."""
    with pytest.raises(typer.Exit) as excinfo, Errors.guard():
        raise BrokenPipeError
    assert excinfo.value.exit_code == 0


def test_the_structlog_adapter_forwards_every_level(tmp_path: Path) -> None:
    log_file = tmp_path / "levels.jsonl"
    EngineLogging.configure_logging(
        EngineVerbosity.resolve_log_plan(verbose=1), log_file=log_file, human_console=False
    )
    try:
        logger = StructlogAppLogger(component="unit")
        bound = logger.bind(run_id="r1")
        logger.debug("d.event")
        logger.info("i.event")
        logger.warning("w.event")
        logger.error("e.event")
        bound.info("bound.event")
    finally:
        logging.getLogger().handlers.clear()

    text = log_file.read_text()
    for event in ("d.event", "i.event", "w.event", "e.event", "bound.event"):
        assert event in text
    assert '"run_id": "r1"' in text


def test_the_null_logger_absorbs_everything() -> None:
    """The default, so nothing is obliged to configure logging in order to run
    -- and so a library consumer never gets output it did not ask for."""
    null = NullAppLogger()
    assert null.bind(run_id="r1") is null
    for level in ("debug", "info", "warning", "error"):
        getattr(null, level)("event", key="value")


def test_a_catalogued_error_ends_with_its_code_and_keeps_line_one() -> None:
    message = Errors.render(UnknownProject("unknown project 123"))
    lines = message.splitlines()
    assert lines[0] == "Error: unknown project 123"
    assert re.fullmatch(r"\(E\d{4}: run `vibey explain E\d{4}`\)", lines[-1])
    hinted = Errors.render(NoEligibleEngine("nothing eligible")).splitlines()
    assert "vibey engines" in " ".join(hinted) and hinted[-1].startswith("(E")


def test_an_error_with_no_entry_still_renders_without_a_code() -> None:
    class Unlisted(VibeyError):
        pass

    assert Errors.render(Unlisted("odd")) == "Error: odd"


def test_a_catalog_that_cannot_load_never_stops_the_error_printing(monkeypatch) -> None:
    from vibey.cli.engine.services.error_catalog import ErrorCatalog

    def broken(cls):
        raise ValueError("error catalog: damaged")

    monkeypatch.setattr(ErrorCatalog, "shipped", classmethod(broken))
    assert Errors.render(UnknownProject("unknown project 123")) == "Error: unknown project 123"
