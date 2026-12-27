# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test status`, `dead-letters` and `requeue` (issue #734), over the in-memory harness."""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from tests.fakes.harness_client import ScriptedHarnessClient
from tests.fakes.harness_composition import InMemoryHarnessComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.harness_dead_letters_command import HarnessDeadLettersCommand
from vibey.cli.engine.services.harness_requeue_command import HarnessRequeueCommand
from vibey.cli.engine.services.harness_status_command import HarnessStatusCommand
from vibey.cli.engine.services.interfaces.harness_dead_letters_command_interface import (
    HarnessDeadLettersCommandInterface,
)
from vibey.cli.engine.services.interfaces.harness_operator_base_interface import (
    HarnessOperatorBaseInterface,
)
from vibey.cli.engine.services.interfaces.harness_requeue_command_interface import (
    HarnessRequeueCommandInterface,
)
from vibey.cli.engine.services.interfaces.harness_status_command_interface import (
    HarnessStatusCommandInterface,
)
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.test_run_record import TestRunRecord
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
NOW = datetime(2026, 1, 1, tzinfo=UTC)
ENVIRONMENT = TestEnvironment("p", "d", "unset", ())


def _record(**changes: object) -> TestRunRecord:
    values: dict[str, object] = {
        "run_id": uuid4(),
        "request_id": uuid4(),
        "key": "a" * 64,
        "attempt": 0,
        "cwd": "/memory/repo",
        "selection": TestSelection(("pytest",), ("-q",), ()),
        "environment": ENVIRONMENT,
        "requester": "test",
        "instance": "memory",
        "pid": 1,
        "delivery_count": 1,
        "started_at": NOW,
        "tree_before": "wt1:" + "0" * 64,
        "load_before": None,
        "log_path": "/memory/log",
    }
    return TestRunRecord(**{**values, **changes})  # type: ignore[arg-type]


def _letter(
    *, record: TestRunRecord | None = None, env_names: tuple[str, ...] = (), minutes: int = 0
) -> DeadLetter:
    return DeadLetter(
        run_id=uuid4(),
        request_id=uuid4(),
        cwd="/memory/repo",
        selection=TestSelection(("pytest",), ("-q",), ()),
        env_names=env_names,
        requester="test",
        outcome=TestOutcome.TIMED_OUT,
        reason="ran past its bound",
        record=record,
        dead_lettered_at=NOW + timedelta(minutes=minutes),
    )


def _invoke(command: object, *args: str):  # type: ignore[no-untyped-def]
    return runner.invoke(Main.app, ["test", *args], obj=command)


def _command(kind, composition: InMemoryHarnessComposition):  # type: ignore[no-untyped-def]
    return kind(composition_factory=lambda *a, **k: composition)


def test_status_text_and_json() -> None:
    comp = InMemoryHarnessComposition()
    comp.lock().seize({"pid": 42, "since": "then", "request_id": "r1", "alive": True})
    running = comp.store().begin(_record())
    requeued = _letter()
    comp.store().dead_letter(requeued)
    assert _invoke(_command(HarnessRequeueCommand, comp), "requeue", str(requeued.run_id))
    answer = comp._client._answer(uuid4())
    comp.store().put_answer(answer)
    command = _command(HarnessStatusCommand, comp)

    text = _invoke(command, "status")

    assert text.exit_code == 0, text.output
    assert "holder: pid 42 (alive) request r1 since then — stop it with: kill 42" in text.output
    assert f"running: run {running.run_id} key {'a' * 12} cwd /memory/repo argv -q" in text.output
    assert f"recent: executed passed run {answer.run_id} key {'0' * 12} memory" in text.output
    parsed = json.loads(_invoke(command, "status", "--json").output)
    assert parsed["holder"]["pid"] == 42
    assert len(parsed["running"]) == len(parsed["recent"]) == 1


def test_status_without_a_holder() -> None:
    comp = InMemoryHarnessComposition()

    result = _invoke(_command(HarnessStatusCommand, comp), "status")

    assert result.output == "holder: none\n"


def test_dead_letters_default_and_all() -> None:
    comp = InMemoryHarnessComposition()
    open_letter, answered = _letter(), _letter(minutes=1)
    comp.store().dead_letter(open_letter)
    comp.store().dead_letter(answered)
    requeue = _command(HarnessRequeueCommand, comp)
    assert _invoke(requeue, "requeue", str(answered.run_id)).exit_code == 0
    command = _command(HarnessDeadLettersCommand, comp)

    default = _invoke(command, "dead-letters").output
    everything = _invoke(command, "dead-letters", "--all").output

    assert str(open_letter.run_id) in default and str(answered.run_id) not in default
    assert "timed_out" in default and "/memory/repo -q — ran past its bound" in default
    assert str(answered.run_id) in everything and "(answered)" in everything
    assert len(json.loads(_invoke(command, "dead-letters", "--json").output)) == 1


def test_dead_letters_counts_malformed() -> None:
    comp = InMemoryHarnessComposition()
    comp.store().put_malformed(b"x", message_id=None, reason="bad", received_at=NOW)

    result = _invoke(_command(HarnessDeadLettersCommand, comp), "dead-letters")

    assert "malformed messages: 1 in /memory/test-harness/malformed" in result.output


def test_requeue_grants_once() -> None:
    comp = InMemoryHarnessComposition()
    letter = _letter()
    comp.store().dead_letter(letter)
    command = _command(HarnessRequeueCommand, comp)

    first = _invoke(command, "requeue", str(letter.run_id), "--wait-seconds", "5", "--full-output")
    again = _invoke(command, "requeue", str(letter.run_id))

    assert first.exit_code == 0, first.output
    assert [request.grant for request in comp._client.submitted] == [True]
    assert comp.store().is_answered(letter.run_id)
    assert comp.closed
    assert again.exit_code == 2
    assert "is already answered" in again.stderr


def test_requeue_unknown_exits_2() -> None:
    command = _command(HarnessRequeueCommand, InMemoryHarnessComposition())

    for wanted in ("not-a-uuid", str(uuid4())):
        result = _invoke(command, "requeue", wanted)
        assert result.exit_code == 2
        assert f"no dead letter {wanted}" in result.stderr


def test_requeue_warns_on_missing_env_and_a_new_key() -> None:
    comp = InMemoryHarnessComposition()
    other = TestEnvironment("other", "d", "unset", ())
    letter = _letter(
        record=_record(environment=other, finished_at=NOW, outcome=TestOutcome.TIMED_OUT),
        env_names=("ABSENT_VARIABLE",),
    )
    comp.store().dead_letter(letter)

    result = _invoke(_command(HarnessRequeueCommand, comp), "requeue", str(letter.run_id))

    assert "warning: ABSENT_VARIABLE is not set in this environment" in result.stderr
    assert "this is a new key" in result.stderr


def test_a_harness_that_cannot_run_leaves_the_letter_unanswered() -> None:
    comp = InMemoryHarnessComposition(fail_client=TestHarnessNotConfigured("no broker"))
    letter = _letter()
    comp.store().dead_letter(letter)

    result = _invoke(_command(HarnessRequeueCommand, comp), "requeue", str(letter.run_id))

    assert result.exit_code == 2
    assert "no broker" in result.stderr
    assert not comp.store().is_answered(letter.run_id)


def test_an_unreadable_config_exits_2(tmp_path: Path) -> None:
    missing = str(tmp_path / "absent.toml")
    for args in (["status"], ["dead-letters"], ["requeue", str(uuid4())]):
        result = runner.invoke(Main.app, ["test", *args, "--config", missing])
        assert result.exit_code == 2
        assert f"vibey test {args[0]}:" in result.stderr


def test_a_named_config_is_loaded(tmp_path: Path) -> None:
    config = tmp_path / "vibey.toml"
    config.write_text('[project]\nname = "scratch"\n')
    seen: list[object] = []

    def factory(loaded: object, environ: object, *, config_path: Path | None) -> object:
        seen.append((loaded is not None, config_path))
        return InMemoryHarnessComposition()

    command = HarnessStatusCommand(composition_factory=factory)  # type: ignore[arg-type]

    assert _invoke(command, "status", "--config", str(config)).exit_code == 0
    assert seen == [(True, config)]


def test_commands_satisfy_their_contracts() -> None:
    assert isinstance(HarnessStatusCommand(), HarnessStatusCommandInterface)
    assert isinstance(HarnessDeadLettersCommand(), HarnessDeadLettersCommandInterface)
    assert isinstance(HarnessRequeueCommand(), HarnessRequeueCommandInterface)
    assert isinstance(HarnessStatusCommand(), HarnessOperatorBaseInterface)


@pytest.mark.parametrize(("holder", "word"), [({"alive": False}, "dead"), ({}, "unknown")])
def test_status_says_how_alive_the_holder_is(holder: dict[str, object], word: str) -> None:
    comp = InMemoryHarnessComposition()
    comp.lock().holder = lambda: {"pid": 7, **holder}  # type: ignore[method-assign]

    result = _invoke(_command(HarnessStatusCommand, comp), "status")

    assert f"holder: pid 7 ({word}) request - since -" in result.output


def test_requeue_prints_the_whole_log_and_keeps_quiet_about_present_variables(
    tmp_path: Path,
) -> None:
    log = tmp_path / "run.log"
    log.write_text("the whole log\n")
    scripted = ScriptedHarnessClient()
    result_with_log = dataclasses.replace(scripted._answer(uuid4()), log_path=str(log))
    comp = InMemoryHarnessComposition(client=ScriptedHarnessClient([result_with_log]))
    letter = _letter(env_names=("PATH",))
    comp.store().dead_letter(letter)

    result = _invoke(
        _command(HarnessRequeueCommand, comp), "requeue", str(letter.run_id), "--full-output"
    )

    assert "the whole log" in result.output
    assert "is not set" not in result.stderr
