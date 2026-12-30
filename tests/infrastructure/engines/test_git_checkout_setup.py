# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A declared setup step runs once per commit of a checkout, before its gates."""

import subprocess
from pathlib import Path

from tests.fakes.build import ScriptedGateRunner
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


async def test_nothing_is_written_where_the_engine_could_redirect_it(tmp_path: Path) -> None:
    """The engine can rewrite a worktree's `.git` and plant links in what it points at."""
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-qm", "a", "--allow-empty")
    before = sorted(p.relative_to(tmp_path) for p in (tmp_path / ".git").rglob("vibey*"))

    await GitCheckoutSetup(SubprocessGateRunner()).ensure(tmp_path, COUNT)

    assert sorted(p.relative_to(tmp_path) for p in (tmp_path / ".git").rglob("vibey*")) == before


async def test_a_checkout_made_again_at_the_same_commit_is_set_up_again(tmp_path: Path) -> None:
    repo, again = tmp_path / "repo", tmp_path / "again"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-qm", "a", "--allow-empty")
    _git(repo, "worktree", "add", "-q", "--detach", str(again))
    setup = GitCheckoutSetup(SubprocessGateRunner())
    await setup.ensure(again, COUNT)

    _git(repo, "worktree", "remove", "--force", str(again))
    _git(repo, "worktree", "add", "-q", "--detach", str(again))
    await setup.ensure(again, COUNT)

    assert _runs(again) == 1


async def test_a_runners_subdirectory_is_part_of_its_checkout(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-qm", "a", "--allow-empty")
    mobile = tmp_path / "mobile"
    mobile.mkdir()
    setup = GitCheckoutSetup(SubprocessGateRunner())

    await setup.ensure(mobile, COUNT)
    await setup.ensure(mobile, COUNT)

    assert _runs(mobile) == 1


async def test_a_directory_with_no_git_pointer_is_set_up_every_time(tmp_path: Path) -> None:
    gates = ScriptedGateRunner()
    setup = GitCheckoutSetup(gates)

    await setup.ensure(tmp_path, "true")
    await setup.ensure(tmp_path, "true")

    assert gates.argvs.count(("true",)) == 2
