# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The host the doctor environment looks at: the processes it runs and the executables it
finds, scripted and recorded in memory."""

from __future__ import annotations

import subprocess
from typing import Any


class ScriptedHostCommands:
    """`run` answers with `stdout` and `returncode`, or raises `failure`; `which` finds only
    what `installed` names."""

    def __init__(
        self,
        stdout: str = "",
        *,
        returncode: int = 0,
        failure: BaseException | None = None,
        installed: str | None = None,
    ) -> None:
        self._stdout = stdout
        self._returncode = returncode
        self._failure = failure
        self._installed = installed
        self.runs: list[list[str]] = []
        self.lookups: list[str] = []

    def run(self, argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.runs.append(argv)
        if self._failure is not None:
            raise self._failure
        return subprocess.CompletedProcess(argv, self._returncode, self._stdout, "")

    def which(self, name: str) -> str | None:
        self.lookups.append(name)
        return self._installed
