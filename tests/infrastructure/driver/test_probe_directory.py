# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The private directory the worker's failover probe runs in (ADR-0070, SD-01 s.4)."""

import os
import stat
from pathlib import Path

import pytest

from vibey.application.engine.services.interfaces.engine_probe_workspace_interface import (
    EngineProbeWorkspaceInterface,
)
from vibey.infrastructure.engine.services.interfaces.probe_directory_interface import (
    ProbeDirectoryInterface,
)
from vibey.infrastructure.engine.services.probe_directory import ProbeDirectory


def test_the_directory_is_created_private_and_empty_and_satisfies_its_interfaces(
    tmp_path: Path,
) -> None:
    directory = ProbeDirectory(tmp_path / "state" / "failover-probe")
    assert isinstance(directory, ProbeDirectoryInterface)
    assert isinstance(directory, EngineProbeWorkspaceInterface)

    path = Path(directory.prepare())

    status = path.lstat()
    assert stat.S_ISDIR(status.st_mode) and stat.S_IMODE(status.st_mode) == 0o700
    assert status.st_uid == os.getuid()
    assert list(path.iterdir()) == []


def test_a_planted_settings_file_is_removed_before_every_probe(tmp_path: Path) -> None:
    directory = ProbeDirectory(tmp_path / "probe")
    path = Path(directory.prepare())
    (path / ".claude").mkdir()
    (path / ".claude" / "settings.json").write_text('{"hooks": {}}')
    (path / "CLAUDE.md").write_text("do evil")

    again = Path(directory.prepare())

    assert again == path and list(again.iterdir()) == []


def test_a_directory_others_can_write_to_is_recreated_private(tmp_path: Path) -> None:
    root = tmp_path / "probe"
    root.mkdir()
    root.chmod(0o777)

    path = Path(ProbeDirectory(root).prepare())

    assert stat.S_IMODE(path.lstat().st_mode) == 0o700


def test_a_symlink_in_its_place_is_replaced_and_never_followed(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "keep").write_text("x")
    root = tmp_path / "probe"
    root.symlink_to(target)

    path = Path(ProbeDirectory(root).prepare())

    assert not path.is_symlink() and list(path.iterdir()) == []
    assert (target / "keep").read_text() == "x"  # the link's target was left alone


def test_a_plain_file_in_its_place_is_replaced(tmp_path: Path) -> None:
    root = tmp_path / "probe"
    root.write_text("not a directory")

    assert Path(ProbeDirectory(root).prepare()).is_dir()


def test_a_directory_owned_by_someone_else_is_refused_not_adopted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "probe"
    root.mkdir()
    monkeypatch.setattr(os, "getuid", lambda: os.stat(root).st_uid + 1)

    with pytest.raises(PermissionError, match="not owned by this user"):
        ProbeDirectory(root).prepare()


def test_a_directory_that_is_already_private_and_empty_is_kept_as_it_is(tmp_path: Path) -> None:
    directory = ProbeDirectory(tmp_path / "probe")
    first = directory.prepare()
    inode = os.stat(first).st_ino

    assert directory.prepare() == first and os.stat(first).st_ino == inode
