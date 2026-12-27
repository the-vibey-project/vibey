# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Moves the tenants' tests into `tests/<layer>/<context>/` (ADR-0116), after the sources moved.

    python scripts/restructure_tests.py --plan
    python scripts/restructure_tests.py --apply

Run after `scripts/restructure.py --apply`: a flat tenant's test is placed by finding the module
it tests under `src/vibey/<layer>/<context>/`. It only moves files and writes the empty
`__init__.py` and conftest shim files; the references inside the tests (fixture paths,
`__file__` arithmetic) are fixed by running them.
"""

from __future__ import annotations

import ast
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from scripts.interfaces.restructure_tests_interface import RestructureTestsInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.restructure_tests_interface import (  # type: ignore[import-not-found,no-redef]
        RestructureTestsInterface,
    )

REPO = Path(__file__).resolve().parents[1]
PLUGINS = "tests/support/plugins"


class RestructureTests(RestructureTestsInterface):
    """Implements `RestructureTestsInterface` over the moves table and a list of tracked files."""

    def __init__(self, repository: Path, config: Mapping[str, Any], tracked: list[str]) -> None:
        self._repository = repository
        self._entries: list[Mapping[str, Any]] = list(config["tests"])
        self._layers = list(config["layers"]["names"])
        self._tracked = tracked
        self._moves: dict[str, str] | None = None

    @classmethod
    def from_repository(cls, repository: Path = REPO) -> RestructureTests:
        """The tool for `repository`, configured from `scripts/restructure_moves.toml`."""
        config = tomllib.loads(
            (repository / "scripts/restructure_moves.toml").read_text(encoding="utf-8")
        )
        listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "ls-files", "-z"], cwd=repository, capture_output=True, text=True, check=True
        ).stdout
        return cls(repository, config, [name for name in listed.split("\0") if name])

    @classmethod
    def main(cls, argv: list[str] | None = None) -> int:
        """`--plan` prints the summary; `--apply` moves the files."""
        args = sys.argv[1:] if argv is None else argv
        tool = cls.from_repository()
        if "--apply" in args:
            print("\n".join(tool.apply()) or "applied")
            return 0
        if "--fix-package-imports" in args:
            left = tool.fix_package_imports(tool.moves_from_git())
            print("\n".join(left) or "package imports fixed")
            return 1 if left else 0
        if "--fix-imports" in args:
            left = tool.fix_imports()
            print("\n".join(left) or "imports fixed")
            return 1 if left else 0
        print(tool.plan())
        return 0

    # -- the mapping --------------------------------------------------------------------------

    def file_moves(self) -> dict[str, str]:
        if self._moves is None:
            moves: dict[str, str] = {}
            for entry in self._entries:
                root = str(entry["root"])
                for path in self._tracked:
                    if path.startswith(root + "/") and "__pycache__" not in path:
                        moves[path] = self._target(entry, path[len(root) + 1 :])
            targets = list(moves.values())
            clash = {t for t in targets if targets.count(t) > 1}
            if clash:
                raise ValueError(f"two files would land on {sorted(clash)[:5]}")
            self._moves = moves
        return self._moves

    def _target(self, entry: Mapping[str, Any], relative: str) -> str:
        context = str(entry["context"])
        parts = relative.split("/")
        if len(parts) == 1 and parts[0] == "conftest.py":
            return f"{PLUGINS}/{context}.py"
        if parts[0] in ("fixtures", "golden"):
            return f"tests/{parts[0]}/{context}/{'/'.join(parts[1:])}"
        if parts[0] == "live":
            return f"tests/live/{context}/{'/'.join(parts[1:])}"
        if entry["kind"] == "layered" and parts[0] in self._layers:
            return f"tests/{parts[0]}/{context}/{'/'.join(parts[1:])}"
        if entry["kind"] == "layered":
            return f"tests/system/{context}/{relative}"
        return f"tests/{self._flat_layer(entry, parts)}/{context}/{relative}"

    def _flat_layer(self, entry: Mapping[str, Any], parts: list[str]) -> str:
        """The layer of the module a flat test names: a subfolder name, else the stem's longest prefix."""
        context = str(entry["context"])
        if len(parts) > 1:
            candidates = [parts[0]]
        else:
            words = PurePosixPath(parts[0]).stem.removeprefix("test_").split("_")
            candidates = ["_".join(words[:keep]) for keep in range(len(words), 0, -1)]
        for candidate in candidates:
            for layer in self._layers:
                base = self._repository / "src/vibey" / layer / context / candidate
                if base.with_suffix(".py").exists() or base.is_dir():
                    return str(layer)
        return str(entry["default_layer"])

    # -- the plan -----------------------------------------------------------------------------

    def plan(self) -> str:
        counts: dict[str, int] = {}
        for new in self.file_moves().values():
            key = "/".join(new.split("/")[:3])
            counts[key] = counts.get(key, 0) + 1
        lines = [f"{len(self.file_moves())} test files move"]
        lines += [f"  {key}: {n}" for key, n in sorted(counts.items())]
        return "\n".join(lines)

    # -- applying -----------------------------------------------------------------------------

    def apply(self) -> list[str]:
        if (self._repository / PLUGINS).exists():
            raise RuntimeError(f"already applied: {PLUGINS} exists")
        moves = self.file_moves()
        for old, new in sorted(moves.items()):
            destination = self._repository / new
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(self._repository / old), str(destination))
        notes = self._shims(moves)
        self._init_files()
        return notes

    def _shims(self, moves: Mapping[str, str]) -> list[str]:
        """One conftest shim per directory a tenant's tests landed in, re-exporting its plugin."""
        notes = []
        for entry in self._entries:
            plugin = f"{PLUGINS}/{entry['context']}.py"
            if not (self._repository / plugin).exists():
                continue
            names = self._fixture_names(self._repository / plugin)
            landed = {
                str(PurePosixPath(new).parent)
                for old, new in moves.items()
                if old.startswith(str(entry["root"]) + "/")
                and new.endswith(".py")
                and not new.startswith(PLUGINS)
            }
            top = sorted(
                d for d in landed if not any(d != o and d.startswith(o + "/") for o in landed)
            )
            module = plugin.removesuffix(".py").replace("/", ".")
            body = (
                f'"""Re-exports the {entry["context"]} context\'s fixtures ({plugin}) for this directory."""\n\n'
                f"from {module} import (  # noqa: F401\n"
                + "".join(f"    {name},\n" for name in names)
                + ")\n"
            )
            for directory in top:
                shim = self._repository / directory / "conftest.py"
                if not shim.exists() and names:
                    shim.write_text(body, encoding="utf-8")
                    notes.append(f"shim: {directory}/conftest.py")
        return notes

    @staticmethod
    def _fixture_names(path: Path) -> list[str]:
        names = []
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                decorated = any("fixture" in ast.unparse(d) for d in node.decorator_list)
                if decorated or node.name.startswith("pytest_"):
                    names.append(node.name)
        return sorted(set(names))

    def _origin_dirs(self) -> set[Path]:
        """Directories that hold a tenant's moved tests, and every directory above them down to `tests/`."""
        found: set[Path] = set()
        contexts = {str(e["context"]) for e in self._entries}
        base = self._repository / "tests"
        for directory in base.rglob("*"):
            if not directory.is_dir() or "__pycache__" in directory.parts:
                continue
            relative = directory.relative_to(base).parts
            if len(relative) >= 2 and relative[1] in contexts:
                found.add(directory)
        for directory in list(found):
            parent = directory.parent
            while parent != base:
                found.add(parent)
                parent = parent.parent
        return found

    def _init_files(self) -> None:
        """An empty `__init__.py` in each tenant-origin directory: 47 test basenames collide otherwise."""
        for directory in sorted(self._origin_dirs()):
            if any(directory.glob("*.py")) or any(d.is_dir() for d in directory.iterdir()):
                init = directory / "__init__.py"
                if not init.exists():
                    init.write_text("", encoding="utf-8")

    # -- the tenants' own `tests.` package ----------------------------------------------------

    def moves_from_git(self) -> dict[str, str]:
        """The moves `apply` made: the plan recomputed over HEAD's file list, kept where the target exists.

        Reading renames back from `git diff -M` misses files whose content changed enough to look
        like a new file, so the mapping is derived the same way `apply` derived it.
        """
        listed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "ls-tree", "-r", "-z", "--name-only", "HEAD"],
            cwd=self._repository,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        head = RestructureTests(
            self._repository,
            {"tests": self._entries, "layers": {"names": self._layers}},
            [name for name in listed.split("\0") if name],
        )
        return {
            old: new for old, new in head.file_moves().items() if (self._repository / new).exists()
        }

    def fix_package_imports(self, moves: Mapping[str, str]) -> list[str]:
        """Re-point `tests.<x>` imports in moved files at where the tenant's own `tests/<x>` went.

        A tenant's tests were a package named `tests` of their own; in the root tree that name is the
        root package, so `from tests.application.fakes import X` must become the new path of the
        file that was `<tenant tests>/application/fakes.py`.
        """
        notes: list[str] = []
        for entry in self._entries:
            root = str(entry["root"])
            table = {
                self._module(old[len(root) + 1 :]): self._module(new)
                for old, new in moves.items()
                if old.startswith(root + "/") and old.endswith(".py")
            }
            for new in moves.values():
                path = self._repository / new
                if self._belongs(old_for=new, moves=moves, root=root) and path.suffix == ".py":
                    notes += self._retarget(path, table)
        return notes

    @staticmethod
    def _belongs(*, old_for: str, moves: Mapping[str, str], root: str) -> bool:
        return any(o.startswith(root + "/") and n == old_for for o, n in moves.items())

    @staticmethod
    def _module(path: str) -> str:
        parts = PurePosixPath(path).with_suffix("").parts
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts)

    def _retarget(self, path: Path, table: Mapping[str, str]) -> list[str]:
        text = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return [f"{path}: does not parse"]
        starts = [0]
        for line in text.splitlines(keepends=True):
            starts.append(starts[-1] + len(line))
        edits: list[tuple[int, int, str]] = []
        notes: list[str] = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.level == 0
                and node.module
                and node.module.split(".")[0] == "tests"
            ):
                tail = node.module.removeprefix("tests").lstrip(".")
                if not tail:
                    continue
                new = table.get(tail)
                if new is None:
                    # `from tests.pkg import module`: the imported names may be submodules.
                    continue
                begin = starts[node.lineno - 1] + node.col_offset + len("from ")
                edits.append((begin, begin + len(node.module), new))
        for begin, end, replacement in sorted(edits, reverse=True):
            text = text[:begin] + replacement + text[end:]
        if edits:
            path.write_text(text, encoding="utf-8")
        return notes

    # -- sibling imports ----------------------------------------------------------------------

    def fix_imports(self) -> list[str]:
        """Make `import helper` (a sibling or tenant-wide helper module) absolute: `from tests.x import helper`."""
        origin = sorted(self._origin_dirs())
        stems: dict[str, list[Path]] = {}
        for directory in origin:
            for module in directory.glob("*.py"):
                if module.name != "__init__.py" and module.name != "conftest.py":
                    stems.setdefault(module.stem, []).append(directory)
            for sub in directory.iterdir():
                if sub.is_dir() and (sub / "__init__.py").exists():
                    stems.setdefault(sub.name, []).append(directory)
        unresolved: list[str] = []
        for directory in origin:
            for path in sorted(directory.glob("*.py")):
                unresolved += self._fix_file(path, directory, stems)
        return unresolved

    def _fix_file(self, path: Path, directory: Path, stems: Mapping[str, list[Path]]) -> list[str]:
        text = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return [f"{path}: does not parse"]
        lines = text.splitlines(keepends=True)
        starts = [0]
        for line in lines:
            starts.append(starts[-1] + len(line))
        edits: list[tuple[int, int, str]] = []
        notes: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                head = node.module.split(".")[0]
                if head not in stems:
                    continue
                home = self._home(head, directory, stems)
                if home is None:
                    notes.append(f"{path}:{node.lineno}: `from {head}` is ambiguous")
                    continue
                dotted = ".".join(home.relative_to(self._repository).parts)
                start = starts[node.lineno - 1] + node.col_offset + len("from ")
                edits.append((start, start + len(head), f"{dotted}.{head}"))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    head = alias.name.split(".")[0]
                    if head not in stems:
                        continue
                    home = self._home(head, directory, stems)
                    if home is None:
                        notes.append(f"{path}:{node.lineno}: `import {alias.name}` is ambiguous")
                    elif alias.name == head:
                        dotted = ".".join(home.relative_to(self._repository).parts)
                        bound = f" as {alias.asname}" if alias.asname else ""
                        end = starts[(node.end_lineno or node.lineno) - 1] + (
                            node.end_col_offset or 0
                        )
                        begin = starts[node.lineno - 1] + node.col_offset
                        edits.append((begin, end, f"from {dotted} import {head}{bound}"))
        if edits:
            for begin, end, replacement in sorted(edits, reverse=True):
                text = text[:begin] + replacement + text[end:]
            path.write_text(text, encoding="utf-8")
        return notes

    def _home(self, head: str, directory: Path, stems: Mapping[str, list[Path]]) -> Path | None:
        """Where the test helper `head` lives: this directory, else the one tenant directory that has it.

        None when it is ambiguous across directories.
        """
        homes = stems[head]
        if directory in homes:
            return directory
        mine = [h for h in homes if directory.parts[2:4] == h.parts[2:4]]
        pool = mine or homes
        return pool[0] if len(pool) == 1 else None
