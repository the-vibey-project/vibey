# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`SearxngFiles`: the settings and the provision record, written atomically, 0600, in a 0700
folder of the person's own, never through a link (ADR-0102)."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from vibey.domain.engine.models.searxng_provision import SearxngProvision
from vibey.domain.engine.services.searxng import Searxng
from vibey.infrastructure.engine.services.interfaces.searxng_files_interface import (
    SearxngFilesInterface,
)
from vibey.infrastructure.engine.services.searxng_files import SearxngFiles

IMAGE = Searxng.SEARXNG_IMAGE
_REAL_PERSONAL = SearxngFiles.__dict__["personal"]
"""Read at import, before the suite's hermetic fixture stands in for it."""


def _hex(counter: list[int]) -> object:
    def token_hex(n: int) -> str:
        counter.append(n)
        return f"{len(counter):x}" * (2 * n) if len(counter) < 10 else "f" * (2 * n)

    return token_hex


def _files(tmp_path: Path, calls: list[int] | None = None) -> SearxngFiles:
    return SearxngFiles(
        tmp_path / "config" / "searxng", token_hex=_hex(calls if calls is not None else [])
    )  # type: ignore[arg-type]


def _ensure(files: SearxngFiles, **changes: object) -> SearxngProvision:
    values: dict[str, object] = {
        "image": IMAGE,
        "port": 28180,
        "label": "dev.vibey.searxng",
        "runtime": "/usr/bin/podman",
        **changes,
    }
    return files.ensure(**values)  # type: ignore[arg-type]


def test_the_files_are_their_interface(tmp_path: Path) -> None:
    assert isinstance(_files(tmp_path), SearxngFilesInterface)


def test_nothing_is_provisioned_until_a_record_is_written(tmp_path: Path) -> None:
    files = _files(tmp_path)
    assert files.read() is None
    assert not files.folder.exists()


def test_ensure_writes_both_files_0600_in_a_0700_folder(tmp_path: Path) -> None:
    files = _files(tmp_path)
    provision = _ensure(files)

    assert provision.marker.startswith("vibey-") and len(provision.marker) == 38
    assert stat.S_IMODE(files.folder.stat().st_mode) == 0o700
    for name in (SearxngFiles.SETTINGS_FILE, SearxngFiles.RECORD_FILE):
        assert stat.S_IMODE((files.folder / name).stat().st_mode) == 0o600
    record = json.loads((files.folder / SearxngFiles.RECORD_FILE).read_text("utf-8"))
    assert record == {
        "image": IMAGE,
        "port": 28180,
        "marker": provision.marker,
        "label": "dev.vibey.searxng",
        "runtime": "/usr/bin/podman",
    }
    settings = (files.folder / SearxngFiles.SETTINGS_FILE).read_text("utf-8")
    assert f'instance_name: "{provision.marker}"' in settings
    assert files.read() == provision
    assert files.settings_path == files.folder / SearxngFiles.SETTINGS_FILE
    assert not [p for p in files.folder.iterdir() if p.name.startswith(".")]  # no staged leftovers


def test_the_secret_and_marker_are_made_once_and_kept(tmp_path: Path) -> None:
    calls: list[int] = []
    files = _files(tmp_path, calls)
    first = _ensure(files)
    settings = (files.folder / SearxngFiles.SETTINGS_FILE).read_text("utf-8")
    again = _ensure(files, port=28181, runtime="/usr/local/bin/docker")

    assert again.marker == first.marker
    assert (again.port, again.runtime) == (28181, "/usr/local/bin/docker")
    assert (files.folder / SearxngFiles.SETTINGS_FILE).read_text("utf-8") == settings
    # Staging names each time; the marker and the secret once, on the first install only.
    assert (calls.count(16), calls.count(32)) == (1, 1)
    assert set(calls) == {8, 16, 32}


def test_settings_lost_are_made_again_with_a_new_marker(tmp_path: Path) -> None:
    files = _files(tmp_path)
    first = _ensure(files)
    (files.folder / SearxngFiles.SETTINGS_FILE).unlink()
    again = _ensure(files)
    assert again.marker != first.marker
    assert f'"{again.marker}"' in (files.folder / SearxngFiles.SETTINGS_FILE).read_text("utf-8")


def test_a_bad_provision_writes_nothing(tmp_path: Path) -> None:
    files = _files(tmp_path)
    with pytest.raises(ValueError, match="image"):
        _ensure(files, image="docker.io/searxng/searxng:latest")
    assert not (files.folder / SearxngFiles.SETTINGS_FILE).exists()
    assert not (files.folder / SearxngFiles.RECORD_FILE).exists()


def test_a_linked_folder_is_refused(tmp_path: Path) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    files = _files(tmp_path)
    files.folder.parent.mkdir(parents=True)
    files.folder.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="link"):
        _ensure(files)
    assert list(elsewhere.iterdir()) == []


@pytest.mark.parametrize("name", [SearxngFiles.SETTINGS_FILE, SearxngFiles.RECORD_FILE])
def test_a_linked_file_is_replaced_never_written_through(tmp_path: Path, name: str) -> None:
    files = _files(tmp_path)
    files.folder.mkdir(parents=True, mode=0o700)
    target = tmp_path / "target"
    target.write_text("keep me", "utf-8")
    (files.folder / name).symlink_to(target)
    _ensure(files)
    assert target.read_text("utf-8") == "keep me"
    assert not (files.folder / name).is_symlink()


def test_a_linked_record_is_never_read(tmp_path: Path) -> None:
    files = _files(tmp_path)
    provision = _ensure(files)
    real = tmp_path / "record.json"
    os.replace(files.folder / SearxngFiles.RECORD_FILE, real)
    (files.folder / SearxngFiles.RECORD_FILE).symlink_to(real)
    with pytest.raises(ValueError, match="link"):
        files.read()
    assert json.loads(real.read_text("utf-8"))["marker"] == provision.marker


def test_a_wider_folder_is_narrowed(tmp_path: Path) -> None:
    files = _files(tmp_path)
    files.folder.mkdir(parents=True, mode=0o755)
    os.chmod(files.folder, 0o755)
    _ensure(files)
    assert stat.S_IMODE(files.folder.stat().st_mode) == 0o700


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        json.dumps({"image": IMAGE}),
        json.dumps({"port": 1}) + "x",
        "[" * 100_000,
    ],
)
def test_a_record_vibey_did_not_write_is_refused(tmp_path: Path, text: str) -> None:
    files = _files(tmp_path)
    files.folder.mkdir(parents=True, mode=0o700)
    (files.folder / SearxngFiles.RECORD_FILE).write_text(text, "utf-8")
    (files.folder / SearxngFiles.RECORD_FILE).chmod(0o600)
    with pytest.raises(ValueError):
        files.read()


def test_settings_ready_only_for_a_regular_file(tmp_path: Path) -> None:
    files = _files(tmp_path)
    assert not files.settings_ready()
    _ensure(files)
    assert files.settings_ready()
    (files.folder / SearxngFiles.SETTINGS_FILE).unlink()
    (files.folder / SearxngFiles.SETTINGS_FILE).symlink_to(tmp_path)
    assert not files.settings_ready()


def test_purge_removes_both_files_and_the_folder(tmp_path: Path) -> None:
    files = _files(tmp_path)
    assert files.purge() == ()
    _ensure(files)
    assert files.purge() == (SearxngFiles.SETTINGS_FILE, SearxngFiles.RECORD_FILE)
    assert not files.folder.exists()
    assert files.read() is None


def test_purge_keeps_a_folder_that_holds_something_else(tmp_path: Path) -> None:
    files = _files(tmp_path)
    _ensure(files)
    (files.folder / "mine.txt").write_text("x", "utf-8")
    assert files.purge() == (SearxngFiles.SETTINGS_FILE, SearxngFiles.RECORD_FILE)
    assert (files.folder / "mine.txt").exists()


def test_the_personal_folder_is_in_the_persons_configuration_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(SearxngFiles, "personal", _REAL_PERSONAL)
    monkeypatch.setattr(
        "vibey.infrastructure.engine.services.user_config_folder.user_config_path",
        lambda name: tmp_path / name,
    )
    assert SearxngFiles.personal().folder == tmp_path / "vibey" / "searxng"
    assert SearxngFiles.personal(tmp_path / "mine").folder == tmp_path / "mine" / "searxng"


def test_a_linked_folder_is_never_read(tmp_path: Path) -> None:
    files = _files(tmp_path)
    _ensure(files)
    elsewhere = tmp_path / "moved"
    os.replace(files.folder, elsewhere)
    files.folder.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="link"):
        files.read()


def test_a_folder_someone_else_owns_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path)
    files.folder.mkdir(parents=True, mode=0o700)
    real = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: real + 1)
    with pytest.raises(ValueError, match="not yours"):
        _ensure(files)
    assert list(files.folder.iterdir()) == []


# -- reading only what the person alone wrote (review B4) --------------------------------------


@pytest.mark.parametrize("name", [SearxngFiles.RECORD_FILE, SearxngFiles.SETTINGS_FILE])
def test_a_fifo_never_hangs_a_reader(tmp_path: Path, name: str) -> None:
    files = _files(tmp_path)
    _ensure(files)
    (files.folder / name).unlink()
    os.mkfifo(files.folder / name, 0o600)
    if name == SearxngFiles.RECORD_FILE:
        with pytest.raises(ValueError, match="not a regular file"):
            files.read()
    else:
        assert not files.settings_ready()


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o660])
def test_a_record_open_to_others_is_refused(tmp_path: Path, mode: int) -> None:
    files = _files(tmp_path)
    _ensure(files)
    os.chmod(files.folder / SearxngFiles.RECORD_FILE, mode)
    with pytest.raises(ValueError, match="yours alone"):
        files.read()
    os.chmod(files.folder / SearxngFiles.SETTINGS_FILE, mode)
    assert not files.settings_ready()


def test_a_folder_open_to_others_is_never_read(tmp_path: Path) -> None:
    files = _files(tmp_path)
    _ensure(files)
    os.chmod(files.folder, 0o750)
    with pytest.raises(ValueError, match="yours alone"):
        files.read()
    assert not files.settings_ready()
    assert files.disabled()  # a folder vibey cannot believe never starts anything


def test_a_record_someone_else_owns_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path)
    _ensure(files)
    real = os.getuid()
    real_fstat = os.fstat

    def other_owner(fd: int) -> os.stat_result:
        found = real_fstat(fd)
        if stat.S_ISREG(found.st_mode):
            values = list(found)
            values[4] = real + 1  # st_uid
            return os.stat_result(values)
        return found

    monkeypatch.setattr(os, "fstat", other_owner)
    with pytest.raises(ValueError, match="yours alone"):
        files.read()


def test_a_record_larger_than_vibey_writes_is_refused(tmp_path: Path) -> None:
    files = _files(tmp_path)
    _ensure(files)
    record = files.folder / SearxngFiles.RECORD_FILE
    record.write_text(" " * (1 << 17), "utf-8")
    with pytest.raises(ValueError, match="larger"):
        files.read()


# -- the pair is written together, or made again (review B7) ----------------------------------


def test_a_failed_second_rename_leaves_no_half_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path)
    real_replace = os.replace

    def crash_on_record(src: str, dst: str, **kwargs: object) -> None:
        if dst == SearxngFiles.RECORD_FILE:
            raise OSError(28, "No space left on device")
        real_replace(src, dst, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", crash_on_record)
    with pytest.raises(OSError, match="space"):
        _ensure(files)
    monkeypatch.setattr(os, "replace", real_replace)
    assert sorted(p.name for p in files.folder.iterdir()) == []  # neither, and no staging


def test_a_pair_left_with_different_markers_is_made_again(tmp_path: Path) -> None:
    """A crash between the two renames (or two writers interleaved) leaves new settings beside
    the old record: the next ensure must not keep a pair that can never pass the check."""
    files = _files(tmp_path)
    first = _ensure(files)
    settings = files.folder / SearxngFiles.SETTINGS_FILE
    other = "vibey-" + "e" * 32
    settings.write_text(settings.read_text("utf-8").replace(first.marker, other), "utf-8")

    again = _ensure(files)

    assert again.marker not in {first.marker, other}
    assert f'instance_name: "{again.marker}"' in settings.read_text("utf-8")
    assert files.read() == again


def test_a_settings_file_vibey_cannot_believe_is_replaced(tmp_path: Path) -> None:
    files = _files(tmp_path)
    first = _ensure(files)
    os.chmod(files.folder / SearxngFiles.SETTINGS_FILE, 0o644)
    again = _ensure(files)
    assert again.marker != first.marker
    assert stat.S_IMODE((files.folder / SearxngFiles.SETTINGS_FILE).stat().st_mode) == 0o600


# -- stopped for good (review B6) ---------------------------------------------------------------


def test_disable_marks_it_and_enable_takes_the_mark_away(tmp_path: Path) -> None:
    files = _files(tmp_path)
    assert not files.disabled()
    files.enable()  # nothing there: nothing to do
    files.disable()
    assert files.disabled()
    assert stat.S_IMODE((files.folder / SearxngFiles.DISABLED_FILE).stat().st_mode) == 0o600
    files.enable()
    assert not files.disabled()
    files.enable()  # idempotent


def test_enable_narrows_a_wide_folder_first(tmp_path: Path) -> None:
    files = _files(tmp_path)
    files.disable()
    os.chmod(files.folder, 0o755)
    files.enable()
    assert stat.S_IMODE(files.folder.stat().st_mode) == 0o700 and not files.disabled()


def test_purge_takes_the_mark_with_it(tmp_path: Path) -> None:
    files = _files(tmp_path)
    _ensure(files)
    files.disable()
    assert files.purge() == (SearxngFiles.SETTINGS_FILE, SearxngFiles.RECORD_FILE)
    assert not files.folder.exists()


def test_a_record_vibey_did_not_write_is_made_again_with_its_settings(tmp_path: Path) -> None:
    files = _files(tmp_path)
    first = _ensure(files)
    (files.folder / SearxngFiles.RECORD_FILE).write_text('{"image": "x"}', "utf-8")
    again = _ensure(files)
    assert again.marker != first.marker and files.read() == again


def test_a_record_of_an_earlier_pin_is_read_installed_only(tmp_path: Path) -> None:
    from vibey.domain.engine.services.searxng_plan import SearxngPlan

    earlier = "docker.io/searxng/searxng@sha256:" + "ab" * 32
    old = SearxngFiles(tmp_path / "config" / "searxng", plan=SearxngPlan(pinned=earlier))
    written = old.ensure(
        image=earlier, port=28180, label="dev.vibey.searxng", runtime="/usr/bin/podman"
    )
    files = _files(tmp_path)
    with pytest.raises(ValueError, match="pins"):
        files.read()
    assert files.read_installed() == written
    assert files.settings_marker() == written.marker
    updated = _ensure(files)  # an update keeps the marker and the settings
    assert updated.marker == written.marker and files.read() == updated


def test_the_settings_marker_is_none_without_believable_settings(tmp_path: Path) -> None:
    files = _files(tmp_path)
    assert files.settings_marker() is None
    _ensure(files)
    os.chmod(files.folder / SearxngFiles.SETTINGS_FILE, 0o644)
    assert files.settings_marker() is None
    assert files.read_installed() is not None
    (files.folder / SearxngFiles.RECORD_FILE).unlink()
    assert files.read_installed() is None
