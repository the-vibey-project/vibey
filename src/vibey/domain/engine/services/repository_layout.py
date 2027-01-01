# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A repository's tracked files as a planner can read them: one line per directory, within a
budget, saying what it left out (pure)."""

import posixpath
from collections.abc import Sequence
from itertools import accumulate

from vibey.domain.engine.services.interfaces.repository_layout_interface import (
    RepositoryLayoutInterface,
)


class RepositoryLayout(RepositoryLayoutInterface):
    def describe(self, paths: Sequence[str], *, limit: int = 40000, per_directory: int = 24) -> str:
        directories: dict[str, list[str]] = {}
        for path in sorted(paths):
            directory, name = posixpath.split(path)
            directories.setdefault(f"{directory or '.'}/", []).append(name)
        # A directory the planner never sees is one it invents names for, so a long
        # listing names fewer files per directory before it leaves any directory out.
        for shown in (per_directory, *(n for n in (12, 6, 3, 1) if n < per_directory)):
            lines = {name: self._line(name, files, shown) for name, files in directories.items()}
            if sum(len(line) + 1 for line in lines.values()) <= limit:
                return "\n".join(lines[name] for name in sorted(lines))
        shallow_first = sorted(lines, key=lambda each: (each.count("/"), each))
        used = accumulate(len(lines[name]) + 1 for name in shallow_first)
        kept = shallow_first[: sum(total <= limit for total in used)]
        listed = [lines[name] for name in sorted(kept)]
        listed.append(f"(+{len(lines) - len(kept)} directories not listed)")
        return "\n".join(listed)

    @staticmethod
    def _line(directory: str, names: Sequence[str], shown: int) -> str:
        line = f"{directory} {' '.join(names[:shown])}"
        return line if len(names) <= shown else f"{line} (+{len(names) - shown} more)"
