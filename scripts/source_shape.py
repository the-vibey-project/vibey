# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The shape of `src/vibey`, read directly from the source (ADR-0117, ADR-0118, ADR-0119).

    python scripts/source_shape.py            # counts by code, then every violation
    python scripts/source_shape.py --counts   # counts only
    python scripts/source_shape.py --strays   # files under src/ that are not code (ADR-0119)

Codes:

    S001  a path outside `<layer>/<context>/<folder>[/interfaces]/<module>.py`
    S002  not exactly one top-level class, or a file not named for it
    S003  a module-level function
    S004  module-level code that is not an import, the docstring, a TYPE_CHECKING block,
          a TypeVar or a type alias (a constant belongs to its class)
    S005  an interface with no class beside it, or one in a shell folder
    S006  an `__init__.py` that is not empty
    S007  a behaving class that does not name its interface as a base, or has none beside it
    S008  an interface that imports more than the standard library and other interfaces
    S009  a shell in a behaviour folder, or behaviour in a shell folder
    S010  an interface file that is not one Protocol named for the file

The layout (layers, contexts, folders) is declared in `[tool.vibey.layout]` in `pyproject.toml`.
The checker is the structural check ADR-0016 promised and ADR-0117 delivers; the tests that
assert it (`tests/meta/test_source_shape.py`) read the same class.
"""

from __future__ import annotations

import ast
import fnmatch
import re
import sys
import tomllib
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

try:
    from scripts.interfaces.source_shape_interface import SourceShapeInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.source_shape_interface import (  # type: ignore[import-not-found,no-redef]
        SourceShapeInterface,
    )

REPO = Path(__file__).resolve().parents[1]


class SourceShape(SourceShapeInterface):
    """Implements `SourceShapeInterface` over a source root and the declared layout."""

    def __init__(self, root: Path, layout: Mapping[str, Any]) -> None:
        self._root = root
        self._layers = set(layout["layers"])
        self._contexts = set(layout["contexts"])
        self._shell_folders = set(layout["shell_folders"])
        self._behaviour_folders = set(layout["behaviour_folders"])
        self._interfaces = str(layout["interface_folder"])
        self._package_data = list(layout.get("package_data", []))
        self._stdlib = set(sys.stdlib_module_names)
        self._ports: set[str] | None = None

    @classmethod
    def from_repository(cls, repository: Path = REPO) -> SourceShape:
        """The checker for `repository`, configured from its `pyproject.toml`."""
        layout = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))["tool"][
            "vibey"
        ]["layout"]
        return cls(repository / str(layout["root"]), layout)

    @classmethod
    def main(cls, argv: list[str] | None = None) -> int:
        """Print the report; exit 1 when the tree departs from the shape."""
        args = sys.argv[1:] if argv is None else argv
        shape = cls.from_repository()
        if "--strays" in args:
            strays = shape.stray_files()
            print("\n".join(strays))
            return 1 if strays else 0
        found = shape.violations()
        for code, number in sorted(shape.counts().items()):
            print(f"{code}  {number}")
        if "--counts" not in args:
            print("\n".join(found))
        return 1 if found else 0

    def counts(self) -> dict[str, int]:
        return dict(Counter(line.split(" ", 1)[0] for line in self.violations()))

    def violations(self) -> list[str]:
        found: list[str] = []
        for path in sorted(self._root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            relative = path.relative_to(self._root).as_posix()
            if any(fnmatch.fnmatch(relative, glob) for glob in self._package_data):
                continue  # package data ships verbatim, whatever its suffix
            found.extend(self._file(path))
        return sorted(found)

    def stray_files(self) -> list[str]:
        strays = []
        for path in sorted(
            p for p in self._root.rglob("*") if p.is_file() and "__pycache__" not in p.parts
        ):
            relative = path.relative_to(self._root).as_posix()
            if path.suffix == ".py" or any(
                fnmatch.fnmatch(relative, glob) for glob in self._package_data
            ):
                continue
            strays.append(relative)
        return strays

    # -- one file -----------------------------------------------------------------------------

    def _file(self, path: Path) -> list[str]:
        relative = path.relative_to(self._root).as_posix()
        parts = path.relative_to(self._root).parts
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if path.name == "__init__.py":
            return [] if not tree.body else [f"S006 {relative}: an __init__.py is empty (ADR-0117)"]
        if path.name == "__main__.py" and len(parts) == 1:
            return []
        place = self._place(parts)
        found = self._module_level(relative, tree)
        if place is None:
            found.append(
                f"S001 {relative}: not <layer>/<context>/<folder>[/{self._interfaces}]/<module>.py (ADR-0115, ADR-0118)"
            )
        classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
        if len(classes) != 1:
            return found + [
                f"S002 {relative}: {len(classes)} top-level classes; there is exactly one (ADR-0117)"
            ]
        cls = classes[0]
        if self._snake(cls.name) != path.stem:
            found.append(
                f"S002 {relative}: the file is named for the class; expected {self._snake(cls.name)}.py"
            )
        if place is None:
            return found  # Which folder it belongs in is decided once it is placed.
        folder, in_interfaces = place
        if in_interfaces:
            return found + self._interface(relative, path, folder, tree, cls)
        if folder in self._shell_folders:
            if self._behaves(cls):
                found.append(
                    f"S009 {relative}: {cls.name} has behaviour; it belongs in a services/ class behind an interface"
                )
            return found
        if not self._behaves(cls):
            found.append(
                f"S009 {relative}: {cls.name} has no behaviour; it is a shell and belongs in models/ or contracts/"
            )
            return found
        expected = f"{self._camel(path.stem)}Interface"
        if expected not in {ast.unparse(base).split("[")[0] for base in cls.bases}:
            found.append(
                f"S007 {relative}: {cls.name} does not name {expected} as a base (ADR-0117)"
            )
        wanted = f"{path.stem.lstrip('_')}_interface.py"
        if not (path.parent / self._interfaces / wanted).exists():
            found.append(f"S007 {relative}: no {self._interfaces}/{wanted} beside it")
        return found

    def _place(self, parts: tuple[str, ...]) -> tuple[str, bool] | None:
        """`(folder, is_interface)` when `parts` fit the layout, else None."""
        if len(parts) not in (4, 5):
            return None
        layer, context, folder = parts[0], parts[1], parts[2]
        if layer not in self._layers or context not in self._contexts:
            return None
        if folder not in self._shell_folders | self._behaviour_folders:
            return None
        if len(parts) == 4:
            return folder, False
        return (folder, True) if parts[3] == self._interfaces else None

    def _module_level(self, relative: str, tree: ast.Module) -> list[str]:
        found = []
        for index, node in enumerate(tree.body):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.append(f"S003 {relative}: module-level function {node.name}() (ADR-0117)")
            elif not self._allowed_at_module_level(node, first=index == 0):
                found.append(
                    f"S004 {relative}: module-level {type(node).__name__} at line {node.lineno}; a constant belongs to its class"
                )
        return found

    def _allowed_at_module_level(self, node: ast.stmt, *, first: bool) -> bool:
        """Imports, classes, the docstring, a TYPE_CHECKING block, a TypeVar or a type alias."""
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef)):
            return True
        if isinstance(node, ast.Expr):
            return first and isinstance(node.value, ast.Constant)
        if isinstance(node, ast.If):
            return ast.unparse(node.test) in ("TYPE_CHECKING", "typing.TYPE_CHECKING")
        return self._is_typing_alias(node)

    @staticmethod
    def _is_typing_alias(node: ast.stmt) -> bool:
        if isinstance(node, ast.TypeAlias):
            return True
        if isinstance(node, ast.AnnAssign):
            return ast.unparse(node.annotation) in ("TypeAlias", "typing.TypeAlias")
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            return ast.unparse(node.value.func) in (
                "TypeVar",
                "typing.TypeVar",
                "ParamSpec",
                "NewType",
            )
        return False

    def _interface(
        self, relative: str, path: Path, folder: str, tree: ast.Module, cls: ast.ClassDef
    ) -> list[str]:
        found = []
        if folder in self._shell_folders:
            found.append(f"S005 {relative}: a shell has no interface (ADR-0117)")
        if not path.stem.endswith("_interface") or cls.name != f"{self._camel(path.stem)}":
            found.append(
                f"S010 {relative}: one Protocol named {self._camel(path.stem)} for the file"
            )
        if not any("Protocol" in ast.unparse(base) for base in cls.bases):
            found.append(f"S010 {relative}: {cls.name} is not a Protocol")
        implemented = path.stem.removesuffix("_interface")
        implementation = path.parent.parent / f"{implemented}.py"
        if (
            folder not in self._shell_folders
            and not implementation.exists()
            and not (path.parent.parent / f"_{implemented}.py").exists()
            and cls.name not in self._port_names()
        ):
            found.append(
                f"S005 {relative}: no {implementation.name} beside {self._interfaces}/, and nothing imports or subclasses {cls.name}"
            )
        found.extend(self._interface_imports(relative, tree))
        return found

    def _interface_imports(self, relative: str, tree: ast.Module) -> list[str]:
        found = []
        under_checking = {
            id(inner) for node in tree.body if isinstance(node, ast.If) for inner in ast.walk(node)
        }
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                modules = [node.module]
            for module in modules:
                top = module.split(".")[0]
                if top in self._stdlib or top == "__future__":
                    continue
                if module.startswith("vibey.") and f".{self._interfaces}" in module:
                    continue
                shell = any(f".{folder}." in f"{module}." for folder in self._shell_folders)
                if module.startswith("vibey.") and shell and id(node) in under_checking:
                    continue
                found.append(
                    f"S008 {relative}: an interface imports {module}; only the standard library and other interfaces"
                )
        return found

    def _port_names(self) -> set[str]:
        """Every simple name some class lists as a base, or some module imports: the ports in use.

        An interface with no class beside it is legitimate when the seam is used elsewhere, which is
        dependency inversion: the inner layer declares the port, an outer layer supplies it, and
        the consumer depends on the port, not on the implementation.
        """
        if self._ports is None:
            names: set[str] = set()
            for source in self._root.rglob("*.py"):
                if "__pycache__" in source.parts:
                    continue
                for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                    if isinstance(node, ast.ClassDef):
                        names.update(
                            ast.unparse(base).split("[")[0].split(".")[-1] for base in node.bases
                        )
                    elif isinstance(node, ast.ImportFrom):
                        names.update(alias.name for alias in node.names)
            self._ports = names
        return self._ports

    # -- classification -------------------------------------------------------------------------

    @staticmethod
    def _behaves(cls: ast.ClassDef) -> bool:
        """True when `cls` has a method that is not a dunder, a property or a (de)serialiser.

        An enumeration, a named tuple or a typed dict is a value, never a behaving class: its
        metaclass cannot take a Protocol base, and the predicates and hooks it carries are part of
        the value it names.
        """
        if {ast.unparse(base).split("[")[0].split(".")[-1] for base in cls.bases} & {
            "Enum",
            "StrEnum",
            "IntEnum",
            "Flag",
            "IntFlag",
            "NamedTuple",
            "TypedDict",
        }:
            return False
        for node in cls.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            decorators = {ast.unparse(d).split("(")[0].split(".")[-1] for d in node.decorator_list}
            if node.name.startswith("__") and node.name.endswith("__"):
                continue
            if decorators & {
                "property",
                "cached_property",
                "field_validator",
                "model_validator",
                "validator",
                "field_serializer",
                "model_serializer",
                "computed_field",
            }:
                continue
            if node.name.startswith(("from_", "to_")):
                continue
            return True
        return False

    @staticmethod
    def _snake(name: str) -> str:
        return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).lower()

    @staticmethod
    def _camel(stem: str) -> str:
        return "".join(word.capitalize() for word in stem.split("_"))


if __name__ == "__main__":
    raise SystemExit(SourceShape.main())
