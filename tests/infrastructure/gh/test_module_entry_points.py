"""`python -m <module>` guards: each runs the module as `__main__` and exits with the
status its entry point returns, so the guard is exercised rather than assumed."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest


def _run_as_main(module: str, argv: list[str], monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "argv", [module, *argv])
    sys.modules.pop(module, None)
    with pytest.raises(SystemExit) as exited:
        runpy.run_module(module, run_name="__main__")
    code = exited.value.code
    assert isinstance(code, int)
    return code


@pytest.mark.parametrize(
    "module",
    [
        "vibey.infrastructure.gh.services.pr_af_local",
        "vibey.infrastructure.gh.services.local_review",
        "vibey.infrastructure.gh.services.approval_check",
    ],
)
def test_help_exits_zero_through_the_main_guard(
    module: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run_as_main(module, ["--help"], monkeypatch) == 0
    assert "usage:" in capsys.readouterr().out


def test_pr_af_main_guard_exits_with_the_commands_status(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("PR_URL", "PR", "GITHUB_REPOSITORY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    code = _run_as_main("vibey.infrastructure.gh.services.pr_af", [], monkeypatch)
    assert code in (0, 1)
