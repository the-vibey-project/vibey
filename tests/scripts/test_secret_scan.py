# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`scripts/secret_scan.py`: a planted credential fails the scan, a clean tree passes, and the
allowlist works by fingerprint and by path but only with a reason.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from scripts import secret_scan as ss

# Built from parts so this file is not itself a finding.
PLANTED = "sk-" + "Q" * 30
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----"
CONFIG = """\
[secret_scan]
skip_globs = ["*.png", "skipped/*"]
max_bytes = 200
"""


def _config(tmp_path: Path, extra: str = "") -> Path:
    path = tmp_path / "scan.toml"
    path.write_text(CONFIG + extra, encoding="utf-8")
    return path


class _Lister:
    def __init__(self, names: Sequence[str]) -> None:
        self._names = names

    def tracked(self, root: Path) -> Sequence[str]:
        return self._names


def test_a_planted_credential_fails_the_scan_and_is_never_printed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "a.py").write_text(f'KEY = "{PLANTED}"\n', encoding="utf-8")
    code = ss.main(["a.py", "--config", str(_config(tmp_path))], root=tmp_path)
    err = capsys.readouterr().err
    assert code == 1
    assert "a.py:1:" in err and "fingerprint" in err
    assert PLANTED not in err


def test_a_private_key_header_fails_the_scan(tmp_path: Path) -> None:
    (tmp_path / "k.pem").write_text(PEM + "\n", encoding="utf-8")
    assert ss.main(["k.pem", "--config", str(_config(tmp_path))], root=tmp_path) == 1


def test_a_clean_tree_passes_and_defaults_to_the_tracked_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "ok.py").write_text("print('hello')\n", encoding="utf-8")
    code = ss.main(["--config", str(_config(tmp_path))], root=tmp_path, lister=_Lister(["ok.py"]))
    assert code == 0
    assert "clean (1 files)" in capsys.readouterr().out


def test_skipped_binary_missing_symlink_and_oversized_files_are_not_read(tmp_path: Path) -> None:
    settings = ss.SecretScanSettings.load(_config(tmp_path))
    scanner = ss.SecretScanner(settings)
    (tmp_path / "skipped").mkdir()
    (tmp_path / "skipped" / "x.txt").write_text(PLANTED, encoding="utf-8")
    (tmp_path / "pic.png").write_text(PLANTED, encoding="utf-8")
    (tmp_path / "bin.dat").write_bytes(b"\0" + PLANTED.encode())
    (tmp_path / "big.txt").write_text(PLANTED + " " * 300, encoding="utf-8")
    (tmp_path / "real.txt").write_text(PLANTED, encoding="utf-8")
    (tmp_path / "link.txt").symlink_to(tmp_path / "real.txt")
    names = ["skipped/x.txt", "pic.png", "bin.dat", "big.txt", "gone.txt", "link.txt"]
    assert scanner.scan_files(tmp_path, names) == []
    assert scanner.skipped == ["big.txt: larger than 200 bytes"]
    assert [f.path for f in scanner.scan_files(tmp_path, ["real.txt"])] == ["real.txt"]


def test_an_unreadable_file_is_named_not_passed(tmp_path: Path) -> None:
    scanner = ss.SecretScanner(ss.SecretScanSettings.load(_config(tmp_path)))
    (tmp_path / "dir.txt").mkdir()
    (tmp_path / "locked.txt").write_text("x", encoding="utf-8")
    (tmp_path / "locked.txt").chmod(0)
    try:
        assert scanner.scan_files(tmp_path, ["locked.txt"]) == []
    finally:
        (tmp_path / "locked.txt").chmod(0o600)
    assert scanner.skipped and scanner.skipped[0].startswith("locked.txt:")


def test_the_allowlist_works_by_fingerprint_and_by_path(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(PLANTED, encoding="utf-8")
    (tmp_path / "b.py").write_text(PLANTED + "x", encoding="utf-8")
    plain = ss.SecretScanner(ss.SecretScanSettings.load(_config(tmp_path)))
    found = plain.scan_files(tmp_path, ["a.py", "b.py"])
    assert len(found) == 2
    by_print = _config(
        tmp_path, f'[[allow]]\nfingerprint = "{found[0].fingerprint}"\nreason = "made up"\n'
    )
    only_b = ss.SecretScanner(ss.SecretScanSettings.load(by_print)).scan_files(
        tmp_path, ["a.py", "b.py"]
    )
    assert [f.path for f in only_b] == ["b.py"]  # a different run, a different fingerprint
    by_path = _config(tmp_path, '[[allow]]\npath = "a.*"\nreason = "a fixture"\n')
    left = ss.SecretScanner(ss.SecretScanSettings.load(by_path)).scan_files(
        tmp_path, ["a.py", "b.py"]
    )
    assert [f.path for f in left] == ["b.py"]


@pytest.mark.parametrize(
    "extra",
    [
        '[[allow]]\npath = "a"\n',
        '[[allow]]\npath = "a"\nreason = "  "\n',
        '[[allow]]\nreason = "names nothing"\n',
    ],
)
def test_an_allow_entry_needs_a_reason_and_a_target(tmp_path: Path, extra: str) -> None:
    with pytest.raises(ss.SecretScanConfigError):
        ss.SecretScanSettings.load(_config(tmp_path, extra))


def test_an_unreadable_configuration_is_exit_2_never_a_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ss.main(["--config", str(tmp_path / "missing.toml")], root=tmp_path) == 2
    bad = tmp_path / "bad.toml"
    bad.write_text("[secret_scan]\nskip_globs = []\n", encoding="utf-8")  # no max_bytes
    assert ss.main(["--config", str(bad)], root=tmp_path) == 2
    assert "secret-scan:" in capsys.readouterr().err


def test_the_git_lister_names_what_git_tracks(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "t.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "add", "t.txt"], cwd=tmp_path, check=True)
    assert ss.GitFileLister().tracked(tmp_path) == ["t.txt"]


def test_the_repository_itself_is_clean() -> None:
    """The scan CI and pre-commit run, run here too: the tree holds no credential-shaped text
    the allowlist does not name."""
    assert ss.main([]) == 0


def test_the_scan_reads_the_families_one_catalogue() -> None:
    from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor

    scanner = ss.SecretScanner(ss.SecretScanSettings.load(ss.DEFAULT_CONFIG))
    for shape in SecretTextRedactor.DEFAULT_SHAPES:
        assert shape in scanner._redactor._shapes  # noqa: SLF001
