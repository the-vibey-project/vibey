# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A declared setup step runs once per commit of a checkout, before its gates."""

import subprocess
from pathlib import Path

from vibey.infrastructure.engine.services.git_checkout_setup import GitCheckoutSetup
from vibey.infrastructure.engine.services.subprocess_gate_runner import SubprocessGateRunner

COUNT = "sh -c 'echo x >> ran'"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True
    )


def _runs(repo: Path) -> int:
    return len((repo / "ran").read_text(encoding="utf-8").splitlines())


async def test_it_runs_once_until_the_checkout_moves(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-qm", "a", "--allow-empty")
    setup = GitCheckoutSetup(SubprocessGateRunner())

    assert await setup.ensure(tmp_path, COUNT) is None
    assert await setup.ensure(tmp_path, COUNT) is None
    assert _runs(tmp_path) == 1

    _git(tmp_path, "commit", "-qm", "b", "--allow-empty")
    assert await setup.ensure(tmp_path, COUNT) is None
    assert _runs(tmp_path) == 2


async def test_a_failing_setup_is_returned_and_tried_again(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-qm", "a", "--allow-empty")
    setup = GitCheckoutSetup(SubprocessGateRunner())

    for _ in range(2):
        result = await setup.ensure(tmp_path, "sh -c 'echo x >> ran; exit 3'")
        assert result is not None and result.returncode == 3
    assert _runs(tmp_path) == 2


async def test_outside_a_repository_it_runs_every_time(tmp_path: Path) -> None:
    setup = GitCheckoutSetup(SubprocessGateRunner())

    await setup.ensure(tmp_path, COUNT)
    await setup.ensure(tmp_path, COUNT)

    assert _runs(tmp_path) == 2
