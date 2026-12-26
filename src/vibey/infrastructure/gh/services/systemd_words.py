# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Quoting for the values written into a systemd unit."""

from __future__ import annotations

from vibey.infrastructure.gh.services.interfaces.systemd_words_interface import (
    SystemdWordsInterface,
)


class SystemdWords(SystemdWordsInterface):
    def text(self, value: str) -> str:
        """A value systemd reads verbatim but expands specifiers in: `%` is doubled."""
        return value.replace("%", "%%")

    def environment(self, value: str) -> str:
        """One `Environment=` assignment, quoted so a space, a quote or a backslash stays part
        of it. `$` is left alone: systemd expands variables in a command line, never in an
        assignment, so doubling it here would write a literal `$$`."""
        quoted = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{self.text(quoted)}"'

    def argument(self, value: str) -> str:
        """One argument of an `ExecStart=` line, quoted so a space, a quote, a backslash, a
        `$` or a `%` in a path stays part of that one argument."""
        quoted = value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$")
        return f'"{self.text(quoted)}"'
