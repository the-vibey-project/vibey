# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A scripted `gh` transport: the real transport with only its process replaced."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import WorkingDirectory


@dataclass(frozen=True)
class ScriptedGhTransport(GhTransport):
    """`respond` is given the argv after `gh` and answers `(returncode, stdout, stderr)`.

    `json`, `probe` and `survey` are the real ones, over this `run`. `calls` records each argv.
    """

    respond: Callable[[list[str]], tuple[int, str, str]] = lambda _args: (0, "", "")
    calls: list[list[str]] = field(default_factory=list)

    def run(
        self,
        args: Sequence[str],
        *,
        cwd: WorkingDirectory | None = None,
        stdin: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        code, out, err = self.respond(list(args))
        return subprocess.CompletedProcess([self.executable, *args], code, out, err)
