# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared selection policy and the affected-tests map file.

The map answers one question, "which test files execute this source file?", from the
coverage data of one instrumented run (`pytest --cov --cov-context=test`: every executed line
is recorded with the test that executed it). It is a CACHE: gitignored, rebuilt by one
command (`vibey-gh test-impact build`), and it carries the commit it was built from so a map
that does not describe the code in front of it is refused (`ImpactSelector`) instead of
trusted.

Reading the coverage data. coverage.py's own reports (`coverage json --show-contexts`, the
`CoverageData` API) expand every line into the list of tests that ran it, which is lines times
tests: for a suite of tens of thousands of tests that is gigabytes and does not finish. The
data file is a documented SQLite database (`file`, `context`, `arc`, `line_bits`), and the
question here is one `SELECT DISTINCT` over it. That is a capability gap in coverage.py's
reporting surface, not a preference, and it is why this module reads the file directly. The
schema is versioned (`coverage_schema`); any version this code was not written against is
refused, so a coverage upgrade fails loudly rather than producing a quiet wrong map.
"""

from __future__ import annotations

import ast
import json
import os
import sqlite3
import tomllib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.ci_areas import CiAreas
from vibey.infrastructure.gh.interfaces.impact_interface import (
    MAP_SCHEMA,
    ImpactConfig,
    ImpactMap,
    ImpactMapError,
    ImpactMapStoreInterface,
    RepoViewInterface,
)

__all__ = ["ImpactConfigLoader", "ImpactMapStore"]

COVERAGE_SCHEMAS = (7,)
CONFIG_FILE = Path(".github/test-impact.toml")

_TABLES = {
    "map": {"path"},
    "sources": {"roots"},
    "tests": {"paths", "file_globs", "always"},
    "select": {"default_base", "new_source_is_full", "full", "inert"},
    "run": {"args"},
}


class ImpactConfigLoader:
    """Reads `.github/test-impact.toml`; a missing file is the defaults, a bad one raises."""

    @classmethod
    def load(cls, path: Path) -> ImpactConfig:
        if not path.is_file():
            return ImpactConfig()
        with path.open("rb") as handle:
            declared = tomllib.load(handle)
        return cls.parse(declared)

    @classmethod
    def parse(cls, declared: Mapping[str, Any]) -> ImpactConfig:
        """Refuses an unknown table or key: a typo in `full` would otherwise weaken the policy
        without a word."""
        for name, table in declared.items():
            if name not in _TABLES or not isinstance(table, dict):
                raise ValueError(f"[{name}] is not a table of the test-impact map")
            unknown = sorted(set(table) - _TABLES[name])
            if unknown:
                raise ValueError(f"[{name}] has unknown keys {unknown}")
        base = ImpactConfig()
        pick = cls._reader(declared)
        return ImpactConfig(
            map_path=pick("map", "path", base.map_path, str),
            source_roots=tuple(pick("sources", "roots", list(base.source_roots), list)),
            test_paths=tuple(pick("tests", "paths", list(base.test_paths), list)),
            test_file_globs=tuple(pick("tests", "file_globs", list(base.test_file_globs), list)),
            always_paths=tuple(pick("tests", "always", list(base.always_paths), list)),
            default_base=pick("select", "default_base", base.default_base, str),
            new_source_is_full=pick("select", "new_source_is_full", base.new_source_is_full, bool),
            full_paths=tuple(pick("select", "full", list(base.full_paths), list)),
            inert_paths=tuple(pick("select", "inert", list(base.inert_paths), list)),
            run_args=tuple(pick("run", "args", list(base.run_args), list)),
        )

    @staticmethod
    def _reader(declared: Mapping[str, Any]) -> Any:
        def pick(table: str, key: str, default: Any, kind: type) -> Any:
            value: Any = declared.get(table, {}).get(key, default)
            if kind is list:
                shaped = isinstance(value, list) and all(isinstance(item, str) for item in value)
            else:
                shaped = isinstance(value, kind)
            if not shaped:
                shape = "a list of strings" if kind is list else f"a {kind.__name__}"
                raise ValueError(f"[{table}] `{key}` must be {shape}")
            return value

        return pick


class ImpactMapStore(ImpactMapStoreInterface):
    """Implements `ImpactMapStoreInterface`; `view` and `config` are only for the static half."""

    def __init__(
        self, *, view: RepoViewInterface | None = None, config: ImpactConfig | None = None
    ) -> None:
        self._view = view
        self._config = config or ImpactConfig()

    # ------------------------------------------------------------------ the file

    def load(self, path: Path) -> ImpactMap:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ImpactMapError(
                f"no map at {path}; build one with `vibey-gh test-impact build`"
            ) from None
        except (OSError, ValueError) as exc:
            raise ImpactMapError(f"the map at {path} cannot be read: {exc}") from exc
        if not isinstance(raw, dict) or raw.get("schema") != MAP_SCHEMA:
            raise ImpactMapError(f"the map at {path} is not schema {MAP_SCHEMA}")
        try:
            return ImpactMap(
                commit=self._text(raw["commit"]),
                dirty=bool(raw["dirty"]),
                built_at=self._text(raw["built_at"]),
                sources=self._table(raw["sources"]),
                imports=self._table(raw["imports"]),
                pytest_returncode=int(raw["pytest_returncode"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ImpactMapError(f"the map at {path} is malformed: {exc!r}") from exc

    @staticmethod
    def _text(value: Any) -> str:
        if not isinstance(value, str) or not value:
            raise TypeError("a commit and a time are non-empty strings")
        return value

    @staticmethod
    def _table(value: Any) -> dict[str, tuple[str, ...]]:
        out: dict[str, tuple[str, ...]] = {}
        for key, tests in value.items():
            if not isinstance(tests, list) or not all(isinstance(t, str) for t in tests):
                raise TypeError(f"{key!r} does not map to a list of test files")
            out[str(key)] = tuple(tests)
        return out

    def write(self, impact: ImpactMap, path: Path) -> None:
        document = {
            "schema": impact.schema,
            "commit": impact.commit,
            "dirty": impact.dirty,
            "built_at": impact.built_at,
            "pytest_returncode": impact.pytest_returncode,
            "sources": {key: list(value) for key, value in sorted(impact.sources.items())},
            "imports": {key: list(value) for key, value in sorted(impact.imports.items())},
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(path.name + ".tmp")
        staging.write_text(json.dumps(document, separators=(",", ":")) + "\n", encoding="utf-8")
        os.replace(staging, path)

    # ------------------------------------------------------------------ the coverage data

    def from_coverage(
        self, data_file: Path, *, root: Path, commit: str, dirty: bool, returncode: int
    ) -> ImpactMap:
        sources = self._contexts(data_file, root)
        return ImpactMap(
            commit=commit,
            dirty=dirty,
            built_at=self._now(),
            sources={key: tuple(sorted(value)) for key, value in sorted(sources.items())},
            imports=self._imports(),
            pytest_returncode=returncode,
        )

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat(timespec="seconds")

    @classmethod
    def _contexts(cls, data_file: Path, root: Path) -> dict[str, set[str]]:
        if not data_file.is_file():
            raise ImpactMapError(f"the instrumented run left no coverage data at {data_file}")
        connection = sqlite3.connect(f"file:{data_file}?mode=ro", uri=True)
        try:
            versions = [row[0] for row in connection.execute("SELECT version FROM coverage_schema")]
            if not set(versions) <= set(COVERAGE_SCHEMAS) or not versions:
                raise ImpactMapError(
                    f"coverage data schema {versions} is not one of {list(COVERAGE_SCHEMAS)}"
                )
            rows = connection.execute(
                "SELECT DISTINCT f.path, c.context FROM file f "
                "JOIN arc a ON a.file_id = f.id JOIN context c ON c.id = a.context_id "
                "UNION "
                "SELECT f.path, c.context FROM file f "
                "JOIN line_bits l ON l.file_id = f.id JOIN context c ON c.id = l.context_id"
            ).fetchall()
        except sqlite3.DatabaseError as exc:
            raise ImpactMapError(f"the coverage data at {data_file} cannot be read: {exc}") from exc
        finally:
            connection.close()
        found: dict[str, set[str]] = {}
        for raw_path, context in rows:
            test = cls._test_file(context)
            relative = cls._relative(raw_path, root)
            if test is not None and relative is not None:
                found.setdefault(relative, set()).add(test)
        return found

    @staticmethod
    def _test_file(context: str) -> str | None:
        """`tests/x.py::test_a[1]|run` is `tests/x.py`; the empty context is import time, which
        belongs to no test. Anything else is a context this code does not understand, and a
        guess here would be a silent hole in the map."""
        if not context:
            return None
        node = context.rsplit("|", 1)[0]
        if "::" not in node:
            raise ImpactMapError(f"unrecognised coverage context {context!r}")
        return node.split("::", 1)[0]

    @staticmethod
    def _relative(raw_path: str, root: Path) -> str | None:
        path = Path(raw_path)
        if not path.is_absolute():
            return path.as_posix()
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return None

    # ------------------------------------------------------------------ what tests import

    def _imports(self) -> dict[str, tuple[str, ...]]:
        view = self._view
        if view is None:
            return {}
        roots = tuple(f"{root.rstrip('/')}/" for root in self._config.source_roots)
        modules = self._modules(view.tracked(".py"), roots)
        found: dict[str, set[str]] = {}
        for test in view.tracked(".py"):
            if not self._is_test(test):
                continue
            for name in self._imported(view.read(test)):
                source = modules.get(name)
                if source is not None:
                    found.setdefault(source, set()).add(test)
        return {key: tuple(sorted(value)) for key, value in sorted(found.items())}

    def _is_test(self, path: str) -> bool:
        name = path.rsplit("/", 1)[-1]
        named = any(fnmatchcase(name, glob) for glob in self._config.test_file_globs)
        return named and any(CiAreas.glob(g).fullmatch(path) for g in self._config.test_paths)

    @staticmethod
    def _modules(paths: Sequence[str], roots: Sequence[str]) -> dict[str, str]:
        """Dotted module name -> tracked source path, for every file under a source root."""
        modules: dict[str, str] = {}
        for path in paths:
            for root in roots:
                if path.startswith(root):
                    dotted = path[len(root) : -len(".py")].replace("/", ".")
                    modules[dotted.removesuffix(".__init__")] = path
        return modules

    @staticmethod
    def _imported(text: str) -> set[str]:
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return set()
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.add(node.module)
                names.update(f"{node.module}.{alias.name}" for alias in node.names)
        return names
