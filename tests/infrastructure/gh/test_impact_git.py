# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The repository view `test-impact` and `cover-changed` read: commits, changes, changed lines.

Most of these run real git in a throwaway repository, because the thing under test is how git
spells a change (`--name-status -z`, `-U0` hunks, untracked files); the error branches use a
scripted runner.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.models.file_change import FileChange
from vibey.infrastructure.gh.models.git_error import GitError
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.repo_view_interface import RepoViewInterface
from vibey.infrastructure.gh.services.repo_view import RepoView


def git(cwd: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        [
            "git",
            "-c",
            "user.name=T",
            "-c",
            "user.email=t@example.com",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


def write(root: Path, name: str, text: str) -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, encoding="utf-8")


@pytest.fixture
def clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name)
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "src/a.py", "".join(f"{n}\n" for n in range(1, 7)))
    write(tmp_path, "src/b.py", "b\n")
    write(tmp_path, "docs/x.md", "x\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


class ScriptedRunner(CommandRunnerInterface):
    """Answers each call from a queue, remembering the argv it saw."""

    def __init__(self, *results: CommandResult) -> None:
        self.results = list(results)
        self.argv: list[list[str]] = []

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None = None
    ) -> CommandResult:
        self.argv.append(list(argv))
        return self.results.pop(0)


# ------------------------------------------------------------------ commits


def test_head_dirty_and_ancestry(clone: Path) -> None:
    view = RepoView(clone)
    first = view.head()
    assert len(first) == 40 and not view.is_dirty()
    write(clone, "src/a.py", "changed\n")
    assert view.is_dirty()
    git(clone, "commit", "-q", "-am", "next")
    assert view.is_ancestor(first, "HEAD") and not view.is_ancestor("HEAD", first)
    assert not view.is_ancestor("not-a-commit", "HEAD")
    assert not view.is_ancestor("--all", "HEAD") and not view.is_ancestor("HEAD", "--all")
    write(clone, "untracked.txt", "u\n")
    assert view.is_dirty()
    assert isinstance(view, RepoViewInterface)


def test_a_failed_git_is_a_git_error() -> None:
    view = RepoView(Path("."), runner=ScriptedRunner(CommandResult(128, "", "not a repository")))
    with pytest.raises(GitError, match=r"git rev-parse HEAD failed \(128\): not a repository"):
        view.head()


# ------------------------------------------------------------------ changes


def test_changes_cover_committed_staged_unstaged_deleted_and_untracked_files(clone: Path) -> None:
    base = git(clone, "rev-parse", "HEAD")
    write(clone, "src/c.py", "committed\n")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "feature")
    write(clone, "src/a.py", "edited\n")  # unstaged
    write(clone, "src/staged.py", "s\n")
    git(clone, "add", "src/staged.py")  # staged and new
    (clone / "src/b.py").unlink()  # deleted
    write(clone, "src/untracked.py", "u\n")
    assert RepoView(clone).changes(base) == [
        FileChange("src/a.py", "M"),
        FileChange("src/b.py", "D"),
        FileChange("src/c.py", "A"),
        FileChange("src/staged.py", "A"),
        FileChange("src/untracked.py", "A"),
    ]


def test_a_base_behind_the_branch_is_not_charged_with_its_newer_changes(clone: Path) -> None:
    git(clone, "checkout", "-q", "-b", "feature")
    write(clone, "src/mine.py", "m\n")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "mine")
    git(clone, "checkout", "-q", "main")
    write(clone, "src/theirs.py", "t\n")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "theirs")
    git(clone, "checkout", "-q", "feature")
    assert RepoView(clone).changes("main") == [FileChange("src/mine.py", "A")]


def test_a_change_the_view_cannot_name_is_a_git_error(clone: Path) -> None:
    view = RepoView(clone)
    with pytest.raises(GitError, match="merge-base"):
        view.changes("no-such-branch")
    for bad in ("", "--all"):
        with pytest.raises(GitError, match="is not a revision"):
            view.changed_lines(bad)


def test_an_unusual_status_letter_is_read_as_a_modification() -> None:
    runner = ScriptedRunner(
        CommandResult(0, "abc\n"),
        CommandResult(0, "T\0src/link.py\0A\0src/new.py\0"),
        CommandResult(0, "src/new.py\0src/loose.py\0"),
    )
    assert RepoView(Path("."), runner=runner).changes("main") == [
        FileChange("src/link.py", "M"),
        FileChange("src/loose.py", "A"),
        FileChange("src/new.py", "A"),
    ]


# ------------------------------------------------------------------ changed lines


def test_changed_lines_are_the_new_side_numbers_of_every_hunk(clone: Path) -> None:
    base = git(clone, "rev-parse", "HEAD")
    # 1..6 becomes 1,3,X,5,6,Y: line 2 deleted (no new-side line), 4 modified (now 3), 7th added.
    write(clone, "src/a.py", "1\n3\nX\n5\n6\nY\n")
    write(clone, "src/new.py", "n1\nn2\nn3\n")  # untracked: every line
    write(clone, "src/empty.py", "")  # untracked and empty: no line
    (clone / "src/b.py").unlink()  # a deleted file has no new side
    git(clone, "add", "src/a.py")
    write(clone, "docs/x.md", "x\nmore\n")
    assert RepoView(clone).changed_lines(base) == {
        "src/a.py": frozenset({3, 6}),
        "docs/x.md": frozenset({2}),
        "src/new.py": frozenset({1, 2, 3}),
    }


def test_a_multi_line_hunk_header_gives_its_whole_range() -> None:
    diff = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -3,0 +4,3 @@\n+a\n+b\n+c\n"
    runner = ScriptedRunner(CommandResult(0, "abc\n"), CommandResult(0, diff), CommandResult(0, ""))
    assert RepoView(Path("."), runner=runner).changed_lines("main") == {
        "x.py": frozenset({4, 5, 6})
    }


# ------------------------------------------------------------------ files


def test_tracked_files_read_and_relative_paths(clone: Path) -> None:
    view = RepoView(clone)
    assert view.tracked(".py") == ["src/a.py", "src/b.py"]
    assert view.tracked(".py", ".md") == ["docs/x.md", "src/a.py", "src/b.py"]
    assert view.tracked() == []
    assert view.read("docs/x.md") == "x\n" and view.read("absent.md") == ""
    assert view.exists("src") and view.exists("src/a.py") and not view.exists("nope")
    assert view.relative(str(clone / "src" / "a.py")) == "src/a.py"
    assert view.relative("src/a.py") == "src/a.py"
    assert view.relative("/elsewhere/x.py") == "/elsewhere/x.py"
