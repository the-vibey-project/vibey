# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The class entries the console scripts and the workflows call: each exits with the status its
`main` returns (no module runs as `__main__` any more, ADR-0117)."""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize(
    ("module", "name"),
    [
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
