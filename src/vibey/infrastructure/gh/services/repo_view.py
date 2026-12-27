# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The repository as the affected-tests selection sees it, read through git.

Forge-agnostic: it asks the local clone only, so it works the same against GitHub, Forgejo or
a repository with no remote. Every comparison is against the MERGE BASE of the named base and
`HEAD`, and against the WORKING TREE rather than `HEAD`, so one coordinate system holds for
a committed change, a staged one, an unstaged one and a new file alike: a pull request behind
its base is not charged with the base's newer changes (the three-dot rule `ci-areas` uses),
and the line numbers of `changed_lines` are the numbers a person sees in the editor.
"""

from __future__ import annotations

import re
from pathlib import Path

from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.models.file_change import FileChange
from vibey.infrastructure.gh.models.git_error import GitError
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.repo_view_interface import RepoViewInterface
from vibey.infrastructure.gh.services.subprocess_runner import SubprocessRunner


class RepoView(RepoViewInterface):
    """Implements `RepoViewInterface` over a clone."""

    _HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

    _STATUSES = {"A": "A", "M": "M", "D": "D", "T": "M", "U": "M", "X": "M"}

    def __init__(self, root: Path, *, runner: CommandRunnerInterface | None = None) -> None:
        self._root = root
        self._runner: CommandRunnerInterface = runner or SubprocessRunner()
        self._listing: list[str] | None = None

    def _git(self, *args: str) -> CommandResult:
        return self._runner.run(["git", *args], self._root)

    def _checked(self, *args: str) -> CommandResult:
        done = self._git(*args)
        if done.returncode:
            raise GitError(f"git {' '.join(args)} failed ({done.returncode}): {done.output}")
        return done

    # ------------------------------------------------------------------ commits

    def head(self) -> str:
        return self._checked("rev-parse", "HEAD").stdout.strip()

    def is_dirty(self) -> bool:
        return bool(self._checked("status", "--porcelain", "--untracked-files=normal").stdout)

    def is_ancestor(self, commit: str, of: str) -> bool:
        if commit.startswith("-") or of.startswith("-"):
            return False
        return self._git("merge-base", "--is-ancestor", commit, of).returncode == 0

    def _merge_base(self, base: str) -> str:
        if not base or base.startswith("-"):
            raise GitError(f"the base {base!r} is not a revision")
        return self._checked("merge-base", base, "HEAD").stdout.strip()

    # ------------------------------------------------------------------ changes

    def changes(self, base: str) -> list[FileChange]:
        mb = self._merge_base(base)
        raw = self._checked("diff", "--name-status", "--no-renames", "-z", mb).stdout
        tokens = [token for token in raw.split("\0") if token]
        found = {
            tokens[i + 1]: RepoView._STATUSES.get(tokens[i][:1], "M")
            for i in range(0, len(tokens) - 1, 2)
        }
        for path in self._untracked():
            found.setdefault(path, "A")
        return [FileChange(path, found[path]) for path in sorted(found)]

    def _untracked(self) -> list[str]:
        raw = self._checked("ls-files", "--others", "--exclude-standard", "-z").stdout
        return [path for path in raw.split("\0") if path]

    def changed_lines(self, base: str) -> dict[str, frozenset[int]]:
        mb = self._merge_base(base)
        diff = self._checked("-c", "core.quotepath=off", "diff", "-U0", "--no-renames", mb).stdout
        lines: dict[str, set[int]] = {}
        current: set[int] | None = None
        for line in diff.splitlines():
            if line.startswith("+++ "):
                target = line[4:]
                current = None if target == "/dev/null" else lines.setdefault(target[2:], set())
                continue
            hunk = RepoView._HUNK.match(line)
            if hunk and current is not None:
                start = int(hunk.group(1))
                count = 1 if hunk.group(2) is None else int(hunk.group(2))
                current.update(range(start, start + count))
        for path in self._untracked():
            lines[path] = set(range(1, len(self.read(path).splitlines()) + 1))
        return {path: frozenset(numbers) for path, numbers in lines.items() if numbers}

    # ------------------------------------------------------------------ files

    def tracked(self, *suffixes: str) -> list[str]:
        if self._listing is None:
            raw = self._checked("ls-files", "-z").stdout
            self._listing = [path for path in raw.split("\0") if path]
        return [path for path in self._listing if path.endswith(suffixes)]

    def read(self, path: str) -> str:
        try:
            return (self._root / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def relative(self, path: str) -> str:
        candidate = Path(path)
        if candidate.is_absolute():
            try:
                return candidate.resolve().relative_to(self._root.resolve()).as_posix()
            except ValueError:
                return candidate.as_posix()
        return candidate.as_posix()

    def exists(self, path: str) -> bool:
        return (self._root / path).exists()
