# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import subprocess
from pathlib import Path

import pytest

from tests.fakes.qwenloop import ScriptedGitWorktree
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.services.qwen_config_parser import QwenConfigParser
from vibey.infrastructure.qwenloop.services.git_worktree import GitWorktree
from vibey.infrastructure.qwenloop.services.gutted_file_guard import GuttedFileGuard
from vibey.infrastructure.qwenloop.services.interfaces.git_worktree_interface import (
    GitWorktreeInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.gutted_file_guard_interface import (
    GuttedFileGuardInterface,
)

_HERE = Path("/repo")


def test_a_long_file_that_lost_most_of_its_lines_is_restored() -> None:
    git = ScriptedGitWorktree([("a.py", 3, 30)], {"a.py": 40})
    assert GuttedFileGuard(git=git).restore_gutted(_HERE) == ("a.py",)
    assert git.restored == ["a.py"]


@pytest.mark.parametrize(
    ("before", "deleted", "restored"), [(39, 39, False), (40, 20, False), (40, 21, True)]
)
def test_the_boundaries_match_the_storm_rule(before: int, deleted: int, restored: bool) -> None:
    git = ScriptedGitWorktree([("a.py", 0, deleted)], {"a.py": before})
    assert GuttedFileGuard(git=git).restore_gutted(_HERE) == (("a.py",) if restored else ())


def test_a_new_file_is_left_alone() -> None:
    git = ScriptedGitWorktree([("new.py", 0, 99)], {})
    assert GuttedFileGuard(git=git).restore_gutted(_HERE) == ()


def test_thresholds_come_from_config() -> None:
    config = QwenConfig(storm_gutted_min_lines=10, storm_gutted_loss_fraction=0.25)
    git = ScriptedGitWorktree([("b.py", 0, 3)], {"b.py": 10})
    assert GuttedFileGuard.from_config(config, git=git).restore_gutted(_HERE) == ("b.py",)
    assert isinstance(GuttedFileGuard.from_config(QwenConfig()), GuttedFileGuard)


def test_the_parser_reads_the_thresholds() -> None:
    parsed = QwenConfigParser().parse(
        {"storm_gutted_min_lines": "10", "storm_gutted_loss_fraction": "0.25"}
    )
    assert (parsed.storm_gutted_min_lines, parsed.storm_gutted_loss_fraction) == (10, 0.25)
    defaults = QwenConfigParser().parse({})
    assert (defaults.storm_gutted_min_lines, defaults.storm_gutted_loss_fraction) == (40, 0.5)


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("storm_gutted_min_lines", 0, "storm_gutted_min_lines must be at least 1"),
        ("storm_gutted_loss_fraction", 0.0, "storm_gutted_loss_fraction must be between 0 and 1"),
        ("storm_gutted_loss_fraction", 1.0, "storm_gutted_loss_fraction must be between 0 and 1"),
        ("storm_gutted_loss_fraction", float("nan"), "must be between 0 and 1"),
    ],
)
def test_bad_thresholds_are_refused(key: str, value: float, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        QwenConfigParser().parse({key: value})
    keyword = {"storm_gutted_min_lines": "min_lines"}.get(key, "loss_fraction")
    with pytest.raises(ValueError, match=message):
        GuttedFileGuard(**{keyword: value})  # type: ignore[arg-type]


def test_against_a_real_repository(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    long = "".join(f"line {number}\n" for number in range(50))
    named = tmp_path / "caf\u00e9 file.py"
    named.write_text(long, encoding="utf-8")
    (tmp_path / "data.bin").write_bytes(b"\x00\x01" * 100)
    git("add", "-A")
    git("commit", "-q", "--no-gpg-sign", "-m", "seed")
    named.write_text("gone\n" * 5, encoding="utf-8")
    (tmp_path / "data.bin").write_bytes(b"\x00")
    (tmp_path / "untracked.py").write_text("x\n", encoding="utf-8")

    worktree = GitWorktree()
    assert worktree.head_line_count(tmp_path, "untracked.py") == 0
    assert worktree.changed_line_counts(tmp_path) == ((named.name, 5, 50),)
    assert GuttedFileGuard().restore_gutted(tmp_path) == (named.name,)
    assert named.read_text(encoding="utf-8") == long


def test_a_directory_that_is_no_repository_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        GitWorktree().changed_line_counts(tmp_path)


def test_guard_and_worktree_satisfy_their_interfaces() -> None:
    assert isinstance(GuttedFileGuard(), GuttedFileGuardInterface)
    assert isinstance(GitWorktree(), GitWorktreeInterface)
