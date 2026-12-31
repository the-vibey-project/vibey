# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A repository's tracked files as a planner can read them: one line per directory, within a
budget, saying what it left out (pure)."""

import posixpath
from collections.abc import Sequence

from vibey.domain.engine.services.interfaces.repository_layout_interface import (
    RepositoryLayoutInterface,
)


class RepositoryLayout(RepositoryLayoutInterface):
    def describe(self, paths: Sequence[str], *, limit: int = 12000, per_directory: int = 24) -> str:
        directories: dict[str, list[str]] = {}
        for path in sorted(paths):
            directory, name = posixpath.split(path)
            directories.setdefault(f"{directory or '.'}/", []).append(name)
        lines: list[str] = []
        used = 0
        for directory, names in sorted(directories.items()):
            line = f"{directory} {' '.join(names[:per_directory])}"
            if len(names) > per_directory:
                line += f" (+{len(names) - per_directory} more)"
            used += len(line) + 1
            if used > limit:
                lines.append(f"(+{len(directories) - len(lines)} directories not listed)")
                break
            lines.append(line)
        return "\n".join(lines)
