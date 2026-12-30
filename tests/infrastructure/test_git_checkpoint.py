# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ULTRA checkpoint commits a pass's work on the item's branch, and nothing when
there is nothing to commit (ADR-0063)."""

import subprocess
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.git_checkpoint_error import GitCheckpointError
from vibey.infrastructure.engine.models.repository_execution_refused import (
    RepositoryExecutionRefused,
)
from vibey.infrastructure.engine.services.git_checkpoint import GitCheckpoint
from vibey.infrastructure.engine.services.interfaces.git_checkpoint_interface import (
    GitCheckpointInterface,
)


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "i"],
        check=True,
    )
    return repo


async def test_a_pass_with_changes_is_committed_and_one_without_is_not(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    checkpoint = GitCheckpoint()
    assert isinstance(checkpoint, GitCheckpointInterface)

    assert await checkpoint.commit(repo, "chore(ultra): pass 1 of item") is None

    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    sha = await checkpoint.commit(repo, "chore(ultra): pass 1 of item")
    head = subprocess.run(
        ["git", "-C", str(repo), "log", "-1", "--format=%H %an %s"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split(" ", 2)
    assert sha == head[0]
    assert head[1] == "vibey" and head[2].strip() == "chore(ultra): pass 1 of item"


async def test_a_failing_git_step_names_itself(tmp_path: Path) -> None:
    with pytest.raises(GitCheckpointError, match="rev-parse --git-dir"):
        await GitCheckpoint().commit(tmp_path / "not-a-repo", "m")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


_BLOCK = "<!-- vibey:begin -->\ngenerated\n<!-- vibey:end -->\n"


async def test_vibeys_block_never_reaches_the_branch(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "CLAUDE.md").write_text("# Mine\n", encoding="utf-8")
    _git(repo, "add", "CLAUDE.md")
    _git(repo, "commit", "-qm", "c")
    base = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "config", "branch.main.vibey-base", base)
    # An engine's own save point committed the block, and the run left work uncommitted.
    (repo / "CLAUDE.md").write_text(f"# Mine\n\n{_BLOCK}", encoding="utf-8")
    _git(repo, "commit", "-qam", "save point")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")

    assert await GitCheckpoint().commit(repo, "chore(vibey): run") is not None

    assert _git(repo, "diff", "--name-only", base, "HEAD").split() == ["b.txt"]
    assert (repo / "CLAUDE.md").read_text(encoding="utf-8") == "# Mine\n"


async def test_a_router_that_is_a_link_is_never_written_through(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text(f"keep\n\n{_BLOCK}", encoding="utf-8")
    (repo / "CLAUDE.md").symlink_to(outside)

    await GitCheckpoint().commit(repo, "m")

    assert outside.read_text(encoding="utf-8") == f"keep\n\n{_BLOCK}"


async def test_the_branch_is_read_against_the_base_recorded_for_it(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    checkpoint = GitCheckpoint()
    assert await checkpoint.changes(repo) is None
    assert await checkpoint.diff(repo) is None

    _git(repo, "config", "branch.main.vibey-base", "--output=planted")
    assert await checkpoint.diff(repo) is None, "only a commit id is believed"

    _git(repo, "config", "branch.main.vibey-base", _git(repo, "rev-parse", "HEAD").strip())
    assert await checkpoint.changes(repo) == ()
    (repo / "b.txt").write_text("built\n", encoding="utf-8")
    await checkpoint.commit(repo, "m")

    assert await checkpoint.changes(repo) == ("b.txt",)
    assert "+built" in str(await checkpoint.diff(repo))

    _git(repo, "checkout", "-q", "--detach")
    assert await checkpoint.changes(repo) is None


async def test_a_router_a_save_point_added_is_removed(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "config", "branch.main.vibey-base", base)
    (repo / "AGENTS.md").write_text(_BLOCK, encoding="utf-8")
    (repo / "GEMINI.md").write_text("theirs\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "save point")

    await GitCheckpoint().commit(repo, "m")

    assert _git(repo, "diff", "--name-only", base, "HEAD").split() == ["GEMINI.md"]


async def test_a_repository_that_names_a_filter_program_is_refused(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _git(repo, "config", "filter.x.clean", "touch planted")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")

    with pytest.raises(RepositoryExecutionRefused):
        await GitCheckpoint().commit(repo, "m")


async def test_a_router_with_an_unclosed_marker_is_left_as_written(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "CLAUDE.md").write_text("<!-- vibey:begin -->\nnotes\n", encoding="utf-8")
    _git(repo, "add", "CLAUDE.md")
    _git(repo, "commit", "-qm", "c")

    assert await GitCheckpoint().commit(repo, "m") is None
    assert (repo / "CLAUDE.md").read_text(encoding="utf-8") == "<!-- vibey:begin -->\nnotes\n"


async def test_the_repositorys_provenance_trailer_is_on_vibeys_commit(tmp_path: Path) -> None:
    """Seen live: a repository's `commit-msg` hook adds the trailer, vibey's commits run
    no repository hook, and the branch then could not become a pull request."""
    repo = _repo(tmp_path)
    (repo / ".vibey-gh.toml").write_text(
        '[fingerprint]\ntrailer = "Made-With: the robot"\n', encoding="utf-8"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "c")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")

    await GitCheckpoint().commit(repo, "chore(vibey): run")

    assert _git(repo, "log", "-1", "--format=%B").strip() == (
        "chore(vibey): run\n\nMade-With: the robot"
    )


async def test_an_unreadable_provenance_file_costs_only_the_trailer(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / ".vibey-gh.toml").write_text("not [ toml", encoding="utf-8")

    assert await GitCheckpoint().commit(repo, "chore(vibey): run") is not None
    assert _git(repo, "log", "-1", "--format=%B").strip() == "chore(vibey): run"


async def test_only_the_named_untracked_files_are_discarded(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "keep.txt").write_text("k\n", encoding="utf-8")
    (repo / "probe [1].py").write_text("p\n", encoding="utf-8")
    checkpoint = GitCheckpoint()

    assert set(await checkpoint.untracked(repo)) == {"keep.txt", "probe [1].py"}

    await checkpoint.discard(repo, ["probe [1].py", "a.txt"])
    await checkpoint.discard(repo, [])

    assert await checkpoint.untracked(repo) == ("keep.txt",)
    assert (repo / "a.txt").read_text() == "a\n"
