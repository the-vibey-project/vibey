# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`Scaffold.main` (the `vibey-bootstrap` console-script target) exits 0 on `--help`.

The module `__main__` guard is retired (a console-script target is a class method), so the
entry is exercised directly."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.services.scaffold import Scaffold


def test_main_exits_zero_on_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        Scaffold.main(["--help"])
    assert exited.value.code == 0
    assert "usage:" in capsys.readouterr().out
