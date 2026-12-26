# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One executable for every console script, the way busybox does it (ADR-0019).

A package manager installs the single file once and links the other names to it; a Windows
shim, which cannot rely on symlinks, passes the name with `--as`.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import PurePath
from types import MappingProxyType
from typing import Final

from vibey.cli.engine.services.entry_point_resolver import EntryPointResolver
from vibey.cli.engine.services.interfaces.entry_point_resolver_interface import (
    EntryPointResolverInterface,
)
from vibey.cli.engine.services.interfaces.multi_call_dispatcher_interface import (
    MultiCallDispatcherInterface,
)


class MultiCallDispatcher(MultiCallDispatcherInterface):
    """Runs the console script an invocation names. It rewrites `sys.argv` for the call, so
    it belongs at a process entry point and is not thread safe."""

    # `[project.scripts]`, in file order; a test fails when the two differ.
    CONSOLE_SCRIPTS: Final[Mapping[str, str]] = MappingProxyType(
        {
            "vibey": "vibey.cli.engine.controllers.main:Main.run",
            "claudeloop": "vibey.cli.claudeloop.controllers.app:App.main",
            "codexloop": "vibey.cli.codexloop.controllers.app_support:AppSupport.main",
            "gptossloop": "vibey.cli.qwenloop.controllers.qwenloop_app:QwenloopApp.gptoss_main",
            "qwenloop": "vibey.cli.qwenloop.controllers.qwenloop_app:QwenloopApp.main",
            "vibey-gh": "vibey.cli.gh.services.cli:Cli.main",
            "vibey-approval-check": (
                "vibey.infrastructure.gh.services.approval_check:ApprovalCheck.main"
            ),
            "vibey-skills": "vibey.cli.skills.services.cli_support:CliSupport.main",
            "vibe-skills": (
                "vibey.cli.skills.services.cli_support:CliSupport.deprecated_alias_main"
            ),
            "vibey-bootstrap": "vibey.infrastructure.bootstrap.services.scaffold:Scaffold.main",
            "azbootstrap": (
                "vibey.infrastructure.bootstrap.services.scaffold:Scaffold.main_azbootstrap"
            ),
        }
    )

    DEFAULT_COMMAND: Final[str] = "vibey"

    def __init__(self, *, resolver: EntryPointResolverInterface | None = None) -> None:
        self._resolver = resolver if resolver is not None else EntryPointResolver()

    def command_for(self, argv: Sequence[str]) -> tuple[str, list[str]]:
        """`(script, its arguments)`; `ValueError` when `--as` names no known script."""
        invoked = PurePath(argv[0]).name if argv else self.DEFAULT_COMMAND
        if invoked.lower().endswith(".exe"):
            invoked = invoked[:-4]
        if len(argv) >= 2 and argv[1] == "--as":
            if len(argv) < 3:
                raise ValueError("--as needs a command name")
            if argv[2] not in self.CONSOLE_SCRIPTS:
                raise ValueError(f"unknown command {argv[2]!r}")
            return argv[2], list(argv[3:])
        if invoked in self.CONSOLE_SCRIPTS:
            return invoked, list(argv[1:])
        # A renamed download, such as `vibey-2.1.0-linux-x86_64`, runs vibey.
        return self.DEFAULT_COMMAND, list(argv[1:])

    def main(self, argv: Sequence[str]) -> int:
        try:
            name, rest = self.command_for(argv)
        except ValueError as error:
            choices = ", ".join(self.CONSOLE_SCRIPTS)
            print(f"vibey: {error}; one of: {choices}", file=sys.stderr)
            return 2
        target = self._resolver.resolve(self.CONSOLE_SCRIPTS[name])
        previous = sys.argv
        sys.argv = [name, *rest]
        try:
            result = target()
        finally:
            sys.argv = previous
        # `True` is an int, and must not become exit code 1.
        return result if isinstance(result, int) and not isinstance(result, bool) else 0
