# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The storm sweep restores what an attempt gutted, and does not count that attempt."""

import subprocess
import sys
from pathlib import Path

import pytest

from tests.fakes.qwenloop import (
    ScriptedGithub,
    ScriptedGuttedFileGuard,
    ScriptedInferenceServer,
)
from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.repo_item import RepoItem
from vibey.infrastructure.qwenloop.models.profiles import Profiles
from vibey.infrastructure.qwenloop.services.interfaces.gutted_file_guard_interface import (
    GuttedFileGuardInterface,
)

# A storm verdict must name every CDD evidence field, or the runner rejects the claim.
_DONE = (
    "```qwenloop-verdict\ncriteria: tests: repository: levels: trajectory: composition: delivery:\n"
    "```\nQWENLOOP_TASK_FULLY_COMPLETE"
)
_HEADING = "## Files restored after the previous attempt"


def _attempt(code: str = "pass") -> list[list[ChatChunk]]:
    call = {"name": "shell", "arguments": {"argv": [sys.executable, "-c", code]}}
    return [[ChatChunk(tool_call=call)], [ChatChunk(text=_DONE)]]


def _sweep(
    repos_root: Path,
    server: ScriptedInferenceServer,
    *,
    guard: GuttedFileGuardInterface | None = None,
    max_attempts: int = 3,
) -> None:
    QwenloopApp._run_storm(
        owner="o",
        repos_root=repos_root,
        repos=["widgets"],
        author="A",
        config=QwenConfig(max_turns=4),
        max_attempts=max_attempts,
        gutted_guard=guard,
        github=ScriptedGithub(issues=[RepoItem(number=1, title="t", body="")]),
        server_for=lambda config: (server, Profiles.PORTABLE),
    )


def _clone(repos_root: Path) -> Path:
    repo = repos_root / "widgets"
    (repo / ".git").mkdir(parents=True)
    return repo


def test_a_gutting_attempt_is_restored_retried_and_not_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _clone(tmp_path)
    guard = ScriptedGuttedFileGuard([("a.py", "b.py"), ()])
    server = ScriptedInferenceServer(_attempt() + _attempt())

    _sweep(tmp_path, server, guard=guard)

    out = capsys.readouterr().out
    assert "widgets issue#1\trestored\ta.py, b.py\n" in out
    assert "widgets issue#1\tattempt 1/3\tclaimed-complete-with-restored-files\t" in out
    assert "widgets issue#1\tcompleted\t" in out and "(attempt 2/3)" in out
    assert "(1/1 items completed)" in out
    assert guard.asked == [repo, repo]
    first = "".join(message.content for message in server.seen[0])
    second = "".join(message.content for message in server.seen[2])
    assert _HEADING not in first
    assert _HEADING in second and "a.py, b.py" in second


def test_a_restored_last_attempt_fails_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _clone(tmp_path)
    server = ScriptedInferenceServer(_attempt())

    _sweep(tmp_path, server, guard=ScriptedGuttedFileGuard([("a.py",)]), max_attempts=1)

    out = capsys.readouterr().out
    assert "widgets issue#1\tfailed\t" in out
    assert "(0/1 items completed)" in out


@pytest.mark.parametrize(
    "error", [OSError("no git"), subprocess.CalledProcessError(128, "git diff")]
)
def test_a_guard_that_cannot_run_is_said_and_the_storm_carries_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    _clone(tmp_path)
    server = ScriptedInferenceServer(_attempt())

    _sweep(tmp_path, server, guard=ScriptedGuttedFileGuard(error=error))

    out = capsys.readouterr().out
    assert f"widgets issue#1\tguard-unavailable\t{error}\n" in out
    assert "(1/1 items completed)" in out


def test_the_default_guard_restores_a_file_a_real_attempt_gutted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "widgets"
    repo.mkdir()
    long = "".join(f"line {number}\n" for number in range(50))
    (repo / "big.py").write_text(long, encoding="utf-8")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "--no-gpg-sign", "-m", "seed"]):
        subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)
    server = ScriptedInferenceServer(_attempt("open('big.py', 'w').write('gone')"))

    _sweep(tmp_path, server, max_attempts=1)

    assert "widgets issue#1\trestored\tbig.py\n" in capsys.readouterr().out
    assert (repo / "big.py").read_text(encoding="utf-8") == long
