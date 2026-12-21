"""`python -m vibey.infrastructure.bootstrap.services.scaffold` exits with `main`'s status."""

from __future__ import annotations

import runpy
import sys

import pytest


def test_main_guard_exits_zero_on_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = "vibey.infrastructure.bootstrap.services.scaffold"
    monkeypatch.setattr(sys, "argv", [module, "--help"])
    sys.modules.pop(module, None)
    with pytest.raises(SystemExit) as exited:
        runpy.run_module(module, run_name="__main__")
    assert exited.value.code == 0
    assert "usage:" in capsys.readouterr().out
