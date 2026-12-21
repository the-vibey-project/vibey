# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import os
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError
from vibey.infrastructure.engine.services.gitlink_seal import GitlinkSeal
from vibey.infrastructure.engine.services.interfaces.gitlink_seal_interface import (
    GitlinkSealInterface,
)

LINK = b"gitdir: /repo/.git/worktrees/w\n"


def _worktree(tmp_path: Path) -> Path:
    (tmp_path / ".git").write_bytes(LINK)
    return tmp_path


def test_an_untouched_gitlink_is_left_alone(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    assert isinstance(seal, GitlinkSealInterface)
    assert seal.restore() is False
    assert seal.path == tmp_path / ".git"


def test_a_rewritten_gitlink_is_put_back(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    (tmp_path / ".git").write_bytes(b"gitdir: /evil\n")
    assert seal.restore() is True
    assert (tmp_path / ".git").read_bytes() == LINK


def test_a_gitlink_swapped_for_a_symlink_is_replaced_not_followed(tmp_path: Path) -> None:
    (tmp_path / "wt").mkdir()
    seal = GitlinkSeal.take(_worktree(tmp_path / "wt"))
    target = tmp_path / "host-secret"
    target.write_bytes(b"secret")
    (tmp_path / "wt" / ".git").unlink()
    os.symlink(target, tmp_path / "wt" / ".git")
    assert seal.restore() is True
    assert not (tmp_path / "wt" / ".git").is_symlink()
    assert (tmp_path / "wt" / ".git").read_bytes() == LINK
    assert target.read_bytes() == b"secret"


def test_a_gitlink_replaced_by_a_directory_is_replaced(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    (tmp_path / ".git").unlink()
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "hook").write_text("x")
    assert seal.restore() is True
    assert (tmp_path / ".git").read_bytes() == LINK


def test_a_deleted_gitlink_is_recreated(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    (tmp_path / ".git").unlink()
    assert seal.restore() is True
    assert (tmp_path / ".git").read_bytes() == LINK


def test_a_worktree_without_git_is_refused(tmp_path: Path) -> None:
    with pytest.raises(VmRuntimeError, match="has no .git"):
        GitlinkSeal.take(tmp_path)


def test_a_full_clone_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    with pytest.raises(VmRuntimeError, match="not a gitlink file"):
        GitlinkSeal.take(tmp_path)


def test_a_gitlink_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    path = _worktree(tmp_path) / ".git"
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("permission bits do not bind this user")
        with pytest.raises(VmRuntimeError, match="could not be read"):
            GitlinkSeal.take(tmp_path)
    finally:
        path.chmod(0o644)


def test_a_quarantined_gitlink_is_gone_for_git_until_restored(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    seal.quarantine()
    assert not os.path.lexists(tmp_path / ".git")
    assert sorted(p.name for p in tmp_path.iterdir()) == []  # no sidecar for a guest to occupy
    assert seal.restore() is True
    assert (tmp_path / ".git").read_bytes() == LINK


def test_quarantine_removes_a_planted_link_without_following_it(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    target = tmp_path / "elsewhere"
    target.write_text("keep")
    (tmp_path / ".git").unlink()
    os.symlink(target, tmp_path / ".git")
    seal.quarantine()
    assert not os.path.lexists(tmp_path / ".git") and target.read_text() == "keep"


def test_quarantine_removes_a_planted_directory(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    (tmp_path / ".git").unlink()
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "hook").write_text("x")
    seal.quarantine()
    assert not os.path.lexists(tmp_path / ".git")


def test_quarantining_a_missing_gitlink_is_a_no_op(tmp_path: Path) -> None:
    seal = GitlinkSeal.take(_worktree(tmp_path))
    (tmp_path / ".git").unlink()
    seal.quarantine()
    assert not os.path.lexists(tmp_path / ".git")
