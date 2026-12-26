# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test-harness execute`: the local backend's detached instance (issue #464)."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from tests.fakes.harness_composition import InMemoryHarnessComposition
from tests.fakes.harness_instance import ScriptedHarnessInstance
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.harness_execute_command import HarnessExecuteCommand
from vibey.cli.engine.services.interfaces.harness_execute_command_interface import (
    HarnessExecuteCommandInterface,
)
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


def _request(cwd: Path, command: tuple[str, ...]) -> TestRunRequest:
    now = datetime.now(UTC)
    return TestRunRequest(
        request_id=uuid4(),
        cwd=str(cwd),
        selection=TestSelection(command, (), ()),
        environment=TestEnvironment("p", "d", "unset", ()),
        env=(),
        fresh=False,
        grant=False,
        requested_at=now,
        start_by=now + timedelta(minutes=5),
        requester="test",
    )


def _written(tmp_path: Path, request: TestRunRequest) -> Path:
    path = tmp_path / "request.json"
    path.write_bytes(TestHarnessCodec().to_bytes(request))
    return path


def _config(tmp_path: Path, command: list[str]) -> Path:
    path = tmp_path / "vibey.toml"
    words = ", ".join(json.dumps(word) for word in command)
    path.write_text(
        f'[project]\nname = "scratch"\n[test_harness]\nstate_dir = "{tmp_path / "state"}"\n'
        f'root = "{tmp_path}"\ndatabase_env = ""\ncommand = [{words}]\n'
    )
    return path


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".gitignore").write_text("__pycache__/\n")
    (repo / "test_ok.py").write_text("def test_ok() -> None:\n    assert True\n")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "one"]):
        subprocess.run([*git, *args], check=True)
    return repo


def test_execute_answers_a_request_end_to_end_with_a_real_composition(tmp_path: Path) -> None:
    command = [sys.executable, "-c", "print('ok')"]
    config = _config(tmp_path, command)
    request = _request(_repo(tmp_path), tuple(command))
    code = HarnessExecuteCommand().run(
        request_file=_written(tmp_path, request), config=config, environ=dict(os.environ)
    )
    assert code == 0
    answer = (tmp_path / "state" / "answers" / f"{request.request_id}.json").read_bytes()
    result = TestHarnessCodec().from_bytes(answer)
    assert result.status is AnswerStatus.EXECUTED  # type: ignore[union-attr]
    assert result.outcome is TestOutcome.PASSED  # type: ignore[union-attr]


def test_a_latch_that_already_fired_abandons_the_run_and_answers_it(tmp_path: Path) -> None:
    latch = SigtermLatch()
    assert latch.arm()
    signal.raise_signal(signal.SIGTERM)
    instance = ScriptedHarnessInstance(block_until_abandoned=True)
    composition = InMemoryHarnessComposition(instance=instance)
    request = _request(tmp_path, ("run",))
    command = HarnessExecuteCommand(composition_factory=lambda *a, **k: composition, latch=latch)
    path = Path(composition.store().put_request(request))
    assert command.run(request_file=path, config=None, environ={}) == 0
    assert instance.abandoned == 1
    answer = composition.store().answer(request.request_id)
    assert answer is not None and answer.outcome is TestOutcome.ABANDONED


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
def test_a_signal_during_the_run_abandons_it(tmp_path: Path, signum: signal.Signals) -> None:
    class Signalled(ScriptedHarnessInstance):
        async def handle(self, request, *, delivery_count=0):  # type: ignore[no-untyped-def]
            signal.raise_signal(signum)
            return await super().handle(request, delivery_count=delivery_count)

    instance = Signalled(block_until_abandoned=True)
    composition = InMemoryHarnessComposition(instance=instance)
    path = Path(composition.store().put_request(_request(tmp_path, ("run",))))
    command = HarnessExecuteCommand(composition_factory=lambda *a, **k: composition)
    assert command.run(request_file=path, config=None, environ={}) == 0
    assert instance.abandoned == 1


def test_a_failing_composition_exits_1_and_names_the_error(tmp_path: Path) -> None:
    def broken(*args: object, **kwargs: object) -> InMemoryHarnessComposition:
        raise ValueError("no such harness")

    said: list[str] = []
    command = HarnessExecuteCommand(
        composition_factory=broken, echo=lambda text, **_: said.append(text)
    )
    assert command.run(request_file=tmp_path / "r.json", config=None, environ={}) == 1
    assert said == ["vibey test-harness execute: no such harness"]


def test_execute_is_hidden_registered_and_satisfies_its_interface() -> None:
    assert isinstance(HarnessExecuteCommand(), HarnessExecuteCommandInterface)
    assert HarnessExecuteCommand.shared() is HarnessExecuteCommand.shared()
    listed = runner.invoke(Main.app, ["--help"])
    assert "test-harness" not in listed.output
    group = runner.invoke(Main.app, ["test-harness", "--help"])
    assert group.exit_code == 0 and "execute" not in group.output
    shown = runner.invoke(Main.app, ["test-harness", "execute", "--help"])
    assert shown.exit_code == 0 and "--request-file" in shown.output


def test_the_command_line_passes_its_options_to_the_command(tmp_path: Path) -> None:
    composition = InMemoryHarnessComposition()
    path = Path(composition.store().put_request(_request(tmp_path, ("run",))))
    command = HarnessExecuteCommand(composition_factory=lambda *a, **k: composition)
    result = runner.invoke(
        HarnessExecuteCommand.harness_app,
        ["execute", "--request-file", str(path)],
        obj=command,
    )
    assert result.exit_code == 0, result.output


@pytest.mark.slow
def test_vibey_test_run_works_end_to_end_on_the_local_backend(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    config = _config(tmp_path, [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"])
    environ = {
        name: value
        for name, value in os.environ.items()
        if name not in ("VIBEY_HARNESS_RUN", "VIBEY_HARNESS_ROUTE") and not name.startswith("COV")
    }

    def run(*extra: str) -> str:
        done = subprocess.run(
            [sys.executable, "-m", "vibey", "test", "run", "--config", str(config), *extra]
            + ["--", "-q"],
            cwd=repo,
            env=environ,
            capture_output=True,
            text=True,
            timeout=150,
        )
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout.splitlines()[0]

    first = r"^vibey test-harness: backend=local run=\S+ key=[0-9a-f]{12} "
    assert re.match(first + "executed$", run())
    assert re.match(first + "reused$", run())
    assert re.match(first + "executed$", run("--fresh"))
