# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Telling one build of a distribution from another at the same version."""

import json
from pathlib import Path

from vibey.infrastructure.gh.services.installed_distributions import InstalledDistributions

COMMIT = "a8be31555b73c9bd887fbe6e35ec4be9643836d1"


def _install(root: Path, origin: object | None, record: str | None = "a.py,sha256=1,1\n") -> None:
    info = root / "demo-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n")
    if record is not None:
        (info / "RECORD").write_text(record)
    if origin is not None:
        text = origin if isinstance(origin, str) else json.dumps(origin)
        (info / "direct_url.json").write_text(text)


def _identity(root: Path) -> str | None:
    return InstalledDistributions(search_path=[str(root)]).build_identity("demo")


def test_a_git_install_is_known_by_its_commit(tmp_path: Path) -> None:
    _install(tmp_path, {"url": "file:///x", "vcs_info": {"vcs": "git", "commit_id": COMMIT}})

    assert _identity(tmp_path) == "a8be31555b73"


def test_a_folder_install_is_known_by_what_it_installed(tmp_path: Path) -> None:
    for name, record in (("one", "a.py,sha256=1,1\n"), ("two", "a.py,sha256=2,1\n")):
        _install(tmp_path / name, {"url": "file:///x", "dir_info": {}}, record)
    _install(tmp_path / "unreadable", "{not json")

    assert _identity(tmp_path / "one") != _identity(tmp_path / "two")
    assert len(str(_identity(tmp_path / "one"))) == 12
    assert _identity(tmp_path / "unreadable") == _identity(tmp_path / "one")


def test_a_release_or_an_unknown_build_has_no_identity_of_its_own(tmp_path: Path) -> None:
    _install(tmp_path / "index", None)
    _install(tmp_path / "archive", {"url": "https://x/y.whl", "archive_info": {}})
    _install(tmp_path / "bare", {"url": "file:///x", "dir_info": {}}, record=None)

    assert _identity(tmp_path / "index") is None
    assert _identity(tmp_path / "archive") is None
    assert _identity(tmp_path / "bare") is None
    assert _identity(tmp_path / "nothing") is None
