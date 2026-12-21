# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Moves everything that is not code out of `src/` to the repository root (ADR-0119).

    python scripts/restructure_root.py --plan
    python scripts/restructure_root.py --apply

The table is `[root]` in `scripts/restructure_moves.toml`. Moves use `git mv`, so history follows;
files that duplicate a root file are removed; then every reference to a moved path is rewritten in
the repository's text files, except the history (ADRs keep their prose, changelogs are records).
"""

from __future__ import annotations

import filecmp
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from scripts.interfaces.restructure_root_interface import RestructureRootInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.restructure_root_interface import (  # type: ignore[import-not-found,no-redef]
        RestructureRootInterface,
    )

REPO = Path(__file__).resolve().parents[1]
CODE = "src/vibey/"


class RestructureRoot(RestructureRootInterface):
    """Implements `RestructureRootInterface` over the `[root]` table and the tracked file list."""

    def __init__(self, repository: Path, config: Mapping[str, Any], tracked: list[str]) -> None:
        root = config["root"]
        self._repository = repository
        self._rows: list[tuple[str, str]] = [(str(m["from"]), str(m["to"])) for m in root["move"]]
        self._delete = root["delete"]
        self._history = tuple(root["history"])
        self._suffixes = tuple(root["text_suffixes"])
        self._tracked = tracked
        self._rewrites: list[tuple[re.Pattern[str], str]] = [
            (re.compile(str(r["pattern"])), str(r["repl"])) for r in root.get("rewrite", [])
        ]
        self._context: Mapping[str, str] = root.get("context", {})

    @classmethod
    def from_repository(cls, repository: Path = REPO) -> RestructureRoot:
        """The tool for `repository`."""
        config = tomllib.loads(
            (repository / "scripts/restructure_moves.toml").read_text(encoding="utf-8")
        )
        listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "ls-files", "-z"], cwd=repository, capture_output=True, text=True, check=True
        ).stdout
        return cls(repository, config, [n for n in listed.split("\0") if n])

    @classmethod
    def main(cls, argv: list[str] | None = None) -> int:
        """`--plan` prints the summary; `--apply` moves, deletes and rewrites."""
        args = sys.argv[1:] if argv is None else argv
        tool = cls.from_repository()
        if "--retarget" in args:
            print(f"{tool.retarget()} files retargeted")
            return 0
        if "--apply" in args:
            notes = tool.apply()
            print("\n".join(notes) or "applied")
            return 1 if notes else 0
        print(tool.plan())
        return 0

    # -- the mapping --------------------------------------------------------------------------

    def _destination(self, path: str) -> str | None:
        for old, new in self._rows:
            if path == old:
                return new
            if path.startswith(old + "/"):
                return new + path[len(old) :]
        return None

    def _is_deleted(self, path: str) -> bool:
        if path.startswith(tuple(self._delete["prefixes"])):
            return True
        if path.endswith("/py.typed") and not path.startswith(CODE):
            return True
        return any(
            path == f"{root}/{base}"
            for root in self._delete["roots"]
            for base in self._delete["basenames"]
        )

    def _candidates(self) -> list[str]:
        return [p for p in self._tracked if p.startswith("src/") and not p.startswith(CODE)]

    def file_moves(self) -> dict[str, str]:
        moves: dict[str, str] = {}
        for path in self._candidates():
            if self._is_deleted(path):
                continue
            target = self._destination(path)
            if target is not None:
                moves[path] = target
        return moves

    def deletions(self) -> list[str]:
        return sorted(p for p in self._candidates() if self._is_deleted(p))

    def leftovers(self) -> list[str]:
        moves = self.file_moves()
        gone = set(self.deletions())
        return sorted(p for p in self._candidates() if p not in moves and p not in gone)

    def _collisions(self) -> dict[str, list[str]]:
        by_target: dict[str, list[str]] = {}
        for old, new in self.file_moves().items():
            by_target.setdefault(new, []).append(old)
        return {new: olds for new, olds in by_target.items() if len(olds) > 1}

    # -- the plan -----------------------------------------------------------------------------

    def plan(self) -> str:
        moves = self.file_moves()
        tops: dict[str, int] = {}
        for new in moves.values():
            key = PurePosixPath(new).parts[0]
            tops[key] = tops.get(key, 0) + 1
        lines = [f"{len(moves)} files move, {len(self.deletions())} are removed"]
        lines += [f"  -> {key}: {n}" for key, n in sorted(tops.items())]
        collisions = self._collisions()
        lines.append(
            f"{len(collisions)} target collisions"
            + (f": {sorted(collisions)[:5]}" if collisions else "")
        )
        left = self.leftovers()
        lines.append(f"{len(left)} files covered by no row" + (f": {left[:8]}" if left else ""))
        return "\n".join(lines)

    # -- applying -----------------------------------------------------------------------------

    def apply(self) -> list[str]:
        notes = [f"collision {new}: {olds}" for new, olds in self._collisions().items()]
        notes += [f"uncovered: {p}" for p in self.leftovers()]
        if notes:
            return notes
        moves = self.file_moves()
        for path in self.deletions():
            self._git("rm", "-q", "-f", "--", path)
        for old, new in sorted(moves.items()):
            destination = self._repository / new
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                if filecmp.cmp(self._repository / old, destination, shallow=False):
                    self._git("rm", "-q", "-f", "--", old)
                    continue
                notes.append(f"differs from the file already at {new}: {old}")
                continue
            self._git("mv", old, new)
        self._rewrite(moves)
        return notes

    def retarget(self) -> int:
        """Apply the `[[root.rewrite]]` rows to the non-history text; return how many files changed."""
        changed = 0
        for name in self._text_files():
            path = self._repository / name
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            updated = text
            for pattern, repl in self._rewrites:
                updated = pattern.sub(self._expander(repl), updated)
            if updated != text:
                path.write_text(updated, encoding="utf-8")
                changed += 1
        return changed

    def _expander(self, repl: str) -> Callable[[re.Match[str]], str]:
        """A substitution function for `repl` that `re.sub` can call per match."""
        return lambda match: self._expand(match, repl)

    def _expand(self, match: re.Match[str], repl: str) -> str:
        """`match.expand(repl)`, with `@<runner>` replaced by that runner's context folder."""
        out = match.expand(repl)
        for key, folder in self._context.items():
            out = out.replace(f"@{key}", folder)
        return out

    def _text_files(self) -> list[str]:
        listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "ls-files", "-z"],
            cwd=self._repository,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return [
            n
            for n in listed.split("\0")
            if n
            and not n.startswith(self._history)
            and n.endswith(self._suffixes)
            and (self._repository / n).is_file()
        ]

    def _git(self, *args: str) -> None:
        # push-gate: not a push (only ever run with local, history-rewriting-free subcommands)
        subprocess.run(["git", *args], cwd=self._repository, check=True, capture_output=True)  # noqa: S603,S607

    def _rewrite(self, moves: Mapping[str, str]) -> None:
        """Rewrite each moved path, and each moved directory, in the repository's text files."""
        pairs: dict[str, str] = {}
        for old, new in self._rows:
            pairs[old] = new
        for old, new in moves.items():
            pairs[old] = new
        ordered = sorted(pairs.items(), key=lambda kv: -len(kv[0]))
        listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "ls-files", "-z"],
            cwd=self._repository,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for name in (n for n in listed.split("\0") if n):
            if name.startswith(self._history) or not name.endswith(self._suffixes):
                continue
            path = self._repository / name
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            updated = text
            for old, new in ordered:
                if old in updated:
                    updated = updated.replace(old, new)
            if updated != text:
                path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(RestructureRoot.main())
