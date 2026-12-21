# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The class entries the console scripts and the workflows call: each exits with the status its
`main` returns (no module runs as `__main__` any more, ADR-0117)."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("module", "name"),
    [
        ("vibey.infrastructure.gh.services.pr_af_local", "PrAfLocal"),
        ("vibey.infrastructure.gh.services.approval_check", "ApprovalCheck"),
    ],
)
def test_help_exits_zero_through_the_class_entry(
    module: str, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    entry = getattr(importlib.import_module(module), name)
    with pytest.raises(SystemExit) as exited:
        entry.main(["--help"])
    assert exited.value.code == 0
    assert "usage:" in capsys.readouterr().out


def test_pr_af_command_main_returns_the_commands_status(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from vibey.infrastructure.gh.services.pr_af_command import PrAfCommand

    for name in ("PR_URL", "PR", "GITHUB_REPOSITORY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    assert PrAfCommand.main() in (0, 1)
