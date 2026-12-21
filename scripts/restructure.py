# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Moves the eight packages into `src/vibey/<layer>/<context>` and rewrites every reference (ADR-0115).

    python scripts/restructure.py --plan     # what would move, changing nothing
    python scripts/restructure.py --apply    # move the files, then rewrite the old names

The mapping is declared in `scripts/restructure_moves.toml`. The rewrite is two passes over each
text file: an AST pass that splits `from <root> import a, b` when the names land in different
modules, then a longest-prefix pass over every dotted name (strings included, so `mock.patch`
targets and entry points follow). Historical records are skipped on purpose. It is one-shot:
`--apply` refuses to run twice, because the new names would be rewritten again.
"""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from scripts.interfaces.restructure_interface import RestructureInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.restructure_interface import (  # type: ignore[import-not-found,no-redef]
        RestructureInterface,
    )

REPO = Path(__file__).resolve().parents[1]
DOTTED = re.compile(r"(?<![\w.])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)")


class Restructure(RestructureInterface):
    """Implements `RestructureInterface` over a moves table and a list of tracked files."""

    def __init__(self, repository: Path, config: Mapping[str, Any], tracked: list[str]) -> None:
        self._repository = repository
        self._packages: list[Mapping[str, Any]] = list(config["package"])
        self._layers = list(config["layers"]["names"])
        self._facade = str(config["layers"]["facade"])
        self._rewrite: Mapping[str, Any] = config["rewrite"]
        self._tracked = tracked
        self._moves: dict[str, str] | None = None
        self._modules: dict[str, str] | None = None
        self._attrs: dict[str, set[str]] = {}

    @classmethod
    def from_repository(cls, repository: Path = REPO) -> Restructure:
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
        """`--plan` prints the summary; `--apply` moves and rewrites, then lists what is left."""
        args = sys.argv[1:] if argv is None else argv
        tool = cls.from_repository()
        if "--apply" in args:
            left = tool.apply()
            print("\n".join(left) or "nothing left over")
            return 1 if left else 0
        print(tool.plan())
        return 0

    # -- the mapping --------------------------------------------------------------------------

    def file_moves(self) -> dict[str, str]:
        if self._moves is None:
            moves: dict[str, str] = {}
            for package in self._packages:
                root = str(package["root"])
                for path in self._tracked:
                    if not path.startswith(root + "/") or "__pycache__" in path:
                        continue
                    relative = path[len(root) + 1 :]
                    target = self._target(package, relative)
                    if target is not None:
                        moves[path] = target
            targets = list(moves.values())
            clash = {t for t in targets if targets.count(t) > 1}
            if clash:
                raise ValueError(f"two files would land on {sorted(clash)[:5]}")
            self._moves = moves
        return self._moves

    def _target(self, package: Mapping[str, Any], relative: str) -> str | None:
        context = str(package["context"])
        parts = relative.split("/")
        if relative == "py.typed":
            return None
        if relative == "__init__.py":
            if package.get("root_init") == "keep":
                return None
            return f"src/vibey/bootstrap/{context}/{self._facade}.py"
        if package["kind"] == "layered":
            if len(parts) == 1:
                return f"src/vibey/bootstrap/{context}/{relative}"
            if parts[0] not in self._layers:
                raise ValueError(
                    f"{package['root']}/{relative}: {parts[0]!r} is not a layer folder"
                )
            return f"src/vibey/{parts[0]}/{context}/{'/'.join(parts[1:])}"
        layer = dict(package.get("layer_overrides", {})).get(relative, package["default_layer"])
        return f"src/vibey/{layer}/{context}/{relative}"

    def module_map(self) -> dict[str, str]:
        if self._modules is None:
            mapping: dict[str, str] = {}
            for package in self._packages:
                root = str(package["root"])
                base = str(package["import_name"]).split(".")
                facade = f"vibey.bootstrap.engine.bootstrap.{package['context']}.{self._facade}"
                if package.get("root_init") != "keep":
                    mapping[str(package["import_name"])] = facade
                for old_path, new_path in self.file_moves().items():
                    if not old_path.startswith(root + "/") or not old_path.endswith(".py"):
                        continue
                    relative = old_path[len(root) + 1 :]
                    if relative == "__init__.py":
                        continue
                    old = base + self._dotted(relative)
                    new = self._dotted(new_path[len("src/") :])
                    for keep in range(len(base) + 1, len(old) + 1):
                        mapping[".".join(old[:keep])] = ".".join(
                            new[: len(new) - (len(old) - keep)]
                        )
            self._modules = mapping
        return self._modules

    @staticmethod
    def _dotted(path: str) -> list[str]:
        parts = list(PurePosixPath(path).with_suffix("").parts)
        return parts[:-1] if parts[-1] == "__init__" else parts

    def _facade_names(self, package: Mapping[str, Any]) -> set[str]:
        """Names a package's own `__init__.py` defines or re-exports (what `pkg.NAME` reaches)."""
        name = str(package["import_name"])
        if name not in self._attrs:
            found: set[str] = set()
            path = self._repository / str(package["root"]) / "__init__.py"
            if path.exists():
                for node in ast.parse(path.read_text(encoding="utf-8")).body:
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                        found.add(node.name)
                    elif isinstance(node, (ast.Import, ast.ImportFrom)):
                        found.update((a.asname or a.name).split(".")[0] for a in node.names)
                    elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                        found.update(t.id for t in targets if isinstance(t, ast.Name))
            self._attrs[name] = found
        return self._attrs[name]

    # -- the plan -----------------------------------------------------------------------------

    def plan(self) -> str:
        moves = self.file_moves()
        by_context: dict[str, int] = {}
        for new in moves.values():
            context = new.split("/")[3]
            by_context[context] = by_context.get(context, 0) + 1
        kept = sum(
            1
            for p in self._tracked
            if self._under_root(p) and p not in moves and not p.endswith("py.typed")
        )
        lines = [
            f"{len(moves)} files move; {len(self.module_map())} module names are rewritten; {kept} stay in place"
        ]
        lines += [f"  {context}: {n}" for context, n in sorted(by_context.items())]
        lines.append(f"{len(self._to_rewrite())} text files are scanned for old names")
        return "\n".join(lines)

    def _under_root(self, path: str) -> bool:
        return any(path.startswith(str(p["root"]) + "/") for p in self._packages)

    def _to_rewrite(self) -> list[str]:
        skip_prefixes = tuple(self._rewrite["skip_prefixes"])
        skip_names = set(self._rewrite["skip_names"])
        only = set(self._rewrite["only_toml"])
        moves = self.file_moves()
        chosen = []
        for path in self._tracked:
            final = moves.get(path, path)
            name = PurePosixPath(final).name
            if final.startswith(skip_prefixes) or name in skip_names or "/.venv/" in final:
                continue
            suffix = PurePosixPath(final).suffix
            if suffix == ".py" or (suffix == ".toml" and name in only):
                chosen.append(path)
        return chosen

    # -- applying -----------------------------------------------------------------------------

    def apply(self) -> list[str]:
        if (self._repository / "src/vibey/domain/engine").exists():
            raise RuntimeError("already applied: src/vibey/domain/engine exists")
        moves = dict(self.file_moves())
        modules = dict(self.module_map())
        for package in self._packages:  # read every old __init__ before anything moves
            self._facade_names(package)
        rewrite_from = [(moves.get(p, p), p) for p in self._to_rewrite()]
        for old, new in sorted(moves.items()):
            destination = self._repository / new
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(self._repository / old), str(destination))
        self._ensure_package_inits()
        left: list[str] = []
        for final, _original in rewrite_from:
            path = self._repository / final
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            new_text, unresolved = self._rewrite_text(
                text, modules, path.suffix == ".py", final, self._old_package(_original)
            )
            left.extend(unresolved)
            if new_text != text:
                path.write_text(new_text, encoding="utf-8")
        return sorted(set(left))

    def _ensure_package_inits(self) -> None:
        base = self._repository / "src/vibey"
        for directory in [
            base,
            *sorted(p for p in base.rglob("*") if p.is_dir() and "__pycache__" not in p.parts),
        ]:
            if any(directory.glob("*.py")) or any(
                d.is_dir() for d in directory.iterdir() if d.name != "__pycache__"
            ):
                init = directory / "__init__.py"
                if not init.exists():
                    init.write_text("", encoding="utf-8")

    # -- rewriting one file -------------------------------------------------------------------

    def _rewrite_text(
        self,
        text: str,
        modules: dict[str, str],
        is_python: bool,
        label: str,
        package: list[str] | None,
    ) -> tuple[str, list[str]]:
        edits: list[tuple[int, int, str]] = []
        unresolved: list[str] = []
        if is_python:
            edits, unresolved = self._import_edits(text, modules, label, package)
        out, cursor = [], 0
        for start, end, replacement in sorted(edits):
            out.append(self._tokens(text[cursor:start], modules))
            out.append(replacement)
            cursor = end
        out.append(self._tokens(text[cursor:], modules))
        return "".join(out), unresolved

    def _tokens(self, text: str, modules: dict[str, str]) -> str:
        return DOTTED.sub(lambda match: self._token(match.group(1), modules), text)

    def _token(self, token: str, modules: dict[str, str]) -> str:
        parts = token.split(".")
        for keep in range(len(parts), 0, -1):
            candidate = ".".join(parts[:keep])
            new = modules.get(candidate)
            if new is None:
                continue
            if (
                self._is_root(candidate)
                and keep != len(parts)
                and parts[keep] not in self._root_names(candidate)
            ):
                return token  # `claudeloop.toml`, not an attribute of the package
            return ".".join([new, *parts[keep:]])
        return token

    def _is_root(self, name: str) -> bool:
        return any(
            str(p["import_name"]) == name and p.get("root_init") != "keep" for p in self._packages
        )

    def _root_names(self, name: str) -> set[str]:
        for package in self._packages:
            if str(package["import_name"]) == name:
                return self._facade_names(package)
        return set()

    def _import_edits(
        self, text: str, modules: dict[str, str], label: str, package: list[str] | None
    ) -> tuple[list[tuple[int, int, str]], list[str]]:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return [], [f"{label}: does not parse; names left as they were"]
        starts, offset = [], 0
        for line in text.splitlines(keepends=True):
            starts.append(offset)
            offset += len(line)
        edits: list[tuple[int, int, str]] = []
        unresolved: list[str] = []
        roots = {str(p["import_name"]) for p in self._packages}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                unresolved.extend(
                    f"{label}:{node.lineno}: bare `import {a.name}` -- fix by hand"
                    for a in node.names
                    if a.name in roots and a.name != "vibey"  # the engine root does not move
                )
                continue
            if not isinstance(node, ast.ImportFrom):
                continue
            absolute = self._absolute(node, package)
            if absolute is None:
                continue
            if node.level == 0 and absolute not in roots:
                continue  # an ordinary absolute import: the token pass renames it in place
            if absolute in roots:
                replacement = self._split(node, absolute, modules, unresolved, label)
            else:
                new_module = self._token(absolute, modules)
                names = ", ".join(
                    a.name + (f" as {a.asname}" if a.asname else "") for a in node.names
                )
                replacement = [f"from {new_module} import {names}"]
            first = starts[node.lineno - 1]
            assert node.end_lineno is not None and node.end_col_offset is not None
            last_line = text.splitlines(keepends=True)[node.end_lineno - 1]
            tail = last_line[node.end_col_offset :].rstrip("\r\n")
            comment = tail.strip() if tail.strip().startswith("#") else ""
            end = starts[node.end_lineno - 1] + node.end_col_offset + (len(tail) if comment else 0)
            indent = " " * node.col_offset
            body = f"\n{indent}".join(replacement)
            edits.append((first + node.col_offset, end, body + (f"  {comment}" if comment else "")))
        return edits, unresolved

    def _absolute(self, node: ast.ImportFrom, package: list[str] | None) -> str | None:
        """The dotted module a `from ... import` names, resolving a relative one against `package`."""
        if node.level == 0:
            return node.module
        if package is None:
            return None
        base = package[: len(package) - (node.level - 1)]
        return ".".join([*base, *([node.module] if node.module else [])])

    def _old_package(self, original: str) -> list[str] | None:
        """The old dotted package that contains the file at `original`, or None outside the eight."""
        for package in self._packages:
            root = str(package["root"])
            if original.startswith(root + "/") and original.endswith(".py"):
                relative = original[len(root) + 1 :]
                parts = [*str(package["import_name"]).split("."), *self._dotted(relative)]
                return parts if relative.endswith("__init__.py") else parts[:-1]
        return None

    def _split(
        self,
        node: ast.ImportFrom,
        root: str,
        modules: dict[str, str],
        unresolved: list[str],
        label: str,
    ) -> list[str]:
        package = next(p for p in self._packages if str(p["import_name"]) == root)
        groups: dict[str, list[str]] = {}
        for alias in node.names:
            name = alias.name
            target = modules.get(f"{root}.{name}")
            if target is not None:
                parent, leaf = target.rsplit(".", 1)
                spelled = (
                    leaf
                    if (alias.asname or name) == leaf and alias.asname is None
                    else f"{leaf} as {alias.asname or name}"
                )
                groups.setdefault(parent, []).append(spelled)
            elif name in self._facade_names(package) or name == "*":
                home = root if package.get("root_init") == "keep" else modules[root]
                groups.setdefault(home, []).append(
                    name + (f" as {alias.asname}" if alias.asname else "")
                )
            else:
                unresolved.append(
                    f"{label}:{node.lineno}: `from {root} import {name}` is neither a module nor a package attribute"
                )
                groups.setdefault(root, []).append(name)
        return [f"from {parent} import {', '.join(names)}" for parent, names in groups.items()]


if __name__ == "__main__":
    raise SystemExit(Restructure.main())
