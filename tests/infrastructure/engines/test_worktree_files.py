# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import os
import stat
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.plain_files import PlainFiles


@pytest.fixture
def host(tmp_path: Path) -> tuple[Path, Path]:
    """(worktree, a host file outside it that holds a secret)."""
    worktree = tmp_path / "wt"
    worktree.mkdir()
    secret = tmp_path / "host-secret.txt"
    secret.write_text("TOP SECRET")
    return worktree, secret


def test_a_symlinked_file_is_refused_and_its_target_is_never_read(
    host: tuple[Path, Path],
) -> None:
    worktree, secret = host
    (worktree / "stop-summary.md").symlink_to(secret)
    with pytest.raises(UntrustedPathError, match="symlink"):
        ContainedFiles(worktree).read_text(worktree / "stop-summary.md")


def test_a_symlinked_directory_on_the_way_is_refused(
    host: tuple[Path, Path], tmp_path: Path
) -> None:
    worktree, secret = host
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "meta.json").write_text('{"status": "finished"}')
    (worktree / ".claudeloop").symlink_to(elsewhere)
    with pytest.raises(UntrustedPathError, match="link"):
        ContainedFiles(worktree).read_text(worktree / ".claudeloop" / "meta.json")


def test_a_write_through_a_planted_directory_link_lands_nowhere_outside(
    host: tuple[Path, Path], tmp_path: Path
) -> None:
    worktree, _ = host
    outside = tmp_path / "outside"
    outside.mkdir()
    (worktree / ".vibey").symlink_to(outside)
    files = ContainedFiles(worktree)
    with pytest.raises(UntrustedPathError):
        files.write_text(worktree / ".vibey" / "plans" / "p.md", "x")
    with pytest.raises(UntrustedPathError):
        files.open_write(worktree / ".vibey" / "diagnostics" / "r.stdout")
    assert list(outside.iterdir()) == []


def test_a_write_onto_a_planted_file_link_does_not_touch_its_target(
    host: tuple[Path, Path],
) -> None:
    worktree, secret = host
    (worktree / "stop.json").symlink_to(secret)
    with pytest.raises(UntrustedPathError):
        ContainedFiles(worktree).write_text(worktree / "stop.json", "overwritten")
    assert secret.read_text() == "TOP SECRET"


def test_a_path_outside_the_worktree_is_refused(host: tuple[Path, Path]) -> None:
    worktree, secret = host
    files = ContainedFiles(worktree)
    for path in (secret, worktree / ".." / "host-secret.txt", worktree):
        with pytest.raises(UntrustedPathError):
            files.read_text(path)


def test_a_fifo_is_refused_rather_than_waited_on(host: tuple[Path, Path]) -> None:
    worktree, _ = host
    os.mkfifo(worktree / "events.jsonl")
    with pytest.raises(UntrustedPathError, match="not a regular file"):
        ContainedFiles(worktree).open_read(worktree / "events.jsonl")


def test_an_ordinary_file_reads_sizes_and_opens(host: tuple[Path, Path]) -> None:
    worktree, _ = host
    (worktree / "a" / "b").mkdir(parents=True)
    path = worktree / "a" / "b" / "meta.json"
    path.write_bytes('{"ok": "é"}'.encode())
    files = ContainedFiles(worktree)
    assert files.read_text(path) == '{"ok": "é"}'
    assert files.size(path) == len(path.read_bytes())
    handle = files.open_read(path)
    assert handle is not None
    with handle:
        assert handle.read() == path.read_bytes()


def test_a_missing_file_or_directory_is_none_not_an_error(host: tuple[Path, Path]) -> None:
    worktree, _ = host
    files = ContainedFiles(worktree)
    for path in (worktree / "nope.md", worktree / "no" / "dir" / "x.md"):
        assert files.read_text(path) is None
        assert files.open_read(path) is None
        assert files.size(path) is None


def test_writes_create_their_directories_and_exclusive_refuses_an_existing_file(
    host: tuple[Path, Path],
) -> None:
    worktree, _ = host
    files = ContainedFiles(worktree)
    path = worktree / ".vibey" / "plans" / "p.md"
    files.write_text(path, "one", exclusive=True)
    assert path.read_text() == "one"
    with pytest.raises(FileExistsError):
        files.write_text(path, "two", exclusive=True)
    files.write_text(path, "three")
    assert path.read_text() == "three"
    with files.open_write(worktree / ".vibey" / "d" / "r.stdout") as handle:
        handle.write("out")
    assert (worktree / ".vibey" / "d" / "r.stdout").read_text() == "out"


def test_an_error_that_is_not_a_link_is_not_called_one(host: tuple[Path, Path]) -> None:
    worktree, _ = host
    locked = worktree / "locked"
    locked.mkdir()
    (locked / "f").write_text("x")
    locked.chmod(0)
    try:
        if os.access(locked, os.R_OK):  # running as root: the denial cannot be provoked
            pytest.skip("directory permissions are not enforced for this user")
        with pytest.raises(PermissionError):
            ContainedFiles(worktree).read_text(locked / "f")
    finally:
        locked.chmod(stat.S_IRWXU)


def test_a_file_where_a_directory_should_be_is_refused(host: tuple[Path, Path]) -> None:
    worktree, _ = host
    (worktree / "runs").write_text("not a dir")
    with pytest.raises(UntrustedPathError):
        ContainedFiles(worktree).read_text(worktree / "runs" / "meta.json")


def test_plain_files_do_the_same_things_over_ordinary_paths(tmp_path: Path) -> None:
    files = PlainFiles()
    path = tmp_path / "x" / "f.txt"
    assert files.read_text(path) is None
    assert files.open_read(path) is None
    assert files.size(path) is None
    files.write_text(path, "hi", exclusive=True)
    assert files.read_text(path) == "hi" and files.size(path) == 2
    handle = files.open_read(path)
    assert handle is not None
    with handle:
        assert handle.read() == b"hi"
    with files.open_write(tmp_path / "y" / "g.txt") as out:
        out.write("g")
    assert (tmp_path / "y" / "g.txt").read_text() == "g"


def test_both_satisfy_the_interface(tmp_path: Path) -> None:
    assert isinstance(ContainedFiles(tmp_path), WorktreeFilesInterface)
    assert isinstance(PlainFiles(), WorktreeFilesInterface)


def test_refusing_reads_answers_a_planted_link_as_absent_and_still_raises_on_writes(
    host: tuple[Path, Path], tmp_path: Path
) -> None:
    from vibey.infrastructure.engine.services.refusing_reads import RefusingReads

    worktree, secret = host
    (worktree / "f").symlink_to(secret)
    (worktree / "d").symlink_to(tmp_path)
    files = RefusingReads(ContainedFiles(worktree))
    assert files.read_text(worktree / "f") is None
    assert files.open_read(worktree / "f") is None
    assert files.size(worktree / "f") is None
    with pytest.raises(UntrustedPathError):
        files.write_text(worktree / "d" / "x", "x")
    with pytest.raises(UntrustedPathError):
        files.open_write(worktree / "d" / "y")
    files.write_text(worktree / "ok.txt", "ok")
    assert files.read_text(worktree / "ok.txt") == "ok"
    handle = files.open_read(worktree / "ok.txt")
    assert handle is not None
    handle.close()
    assert files.size(worktree / "ok.txt") == 2
    with files.open_write(worktree / "w.txt") as out:
        out.write("w")


def test_a_directory_removed_under_a_write_is_an_error_not_a_skipped_write(
    host: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree, _ = host
    files = ContainedFiles(worktree)
    monkeypatch.setattr(files, "_parent", lambda parts, *, create: None)
    with pytest.raises(FileNotFoundError, match="vanished"):
        files.write_text(worktree / "a" / "b.txt", "x")
