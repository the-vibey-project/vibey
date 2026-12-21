# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test-impact policy file and the map file: reading, validating, writing, folding.

The coverage data file is a SQLite database `coverage.py` writes; these tests fabricate small
ones with the same tables, so the fold is pinned without running a suite (the end-to-end test
runs a real one).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_impact_selector import CONFIG, FakeView
from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_map_error import ImpactMapError
from vibey.infrastructure.gh.models.impact_map_support import ImpactMapSupport
from vibey.infrastructure.gh.repositories.impact_map_store import ImpactMapStore
from vibey.infrastructure.gh.services.impact_config_loader import ImpactConfigLoader
from vibey.infrastructure.gh.services.impact_map import ImpactMap
from vibey.infrastructure.gh.services.interfaces.impact_map_store_interface import (
    ImpactMapStoreInterface,
)

ROOT = Path(__file__).resolve().parents[3]
MAP = ImpactMap(
    commit="a" * 40,
    dirty=False,
    built_at="2026-12-19T00:00:00+00:00",
    sources={"src/p/a.py": ("tests/test_a.py", "tests/test_b.py")},
    imports={"src/p/b.py": ("tests/test_b.py",)},
    pytest_returncode=1,
)


# ------------------------------------------------------------------ the policy file


def test_a_missing_policy_file_is_the_defaults(tmp_path: Path) -> None:
    assert ImpactConfigLoader.load(tmp_path / "absent.toml") == ImpactConfig()


def test_the_defaults_are_what_the_loader_gives_an_empty_declaration() -> None:
    assert ImpactConfigLoader.parse({}) == ImpactConfig()


def test_a_policy_file_overrides_every_key(tmp_path: Path) -> None:
    path = tmp_path / "policy.toml"
    path.write_text(
        '[map]\npath = "m.json"\n[sources]\nroots = ["lib"]\n'
        '[tests]\npaths = ["t/**"]\nfile_globs = ["t_*.py"]\nalways = ["t/meta"]\n'
        '[select]\ndefault_base = "main"\nnew_source_is_full = true\nfull = ["x"]\ninert = ["y"]\n'
        '[run]\nargs = ["-q"]\n',
        encoding="utf-8",
    )
    assert ImpactConfigLoader.load(path) == ImpactConfig(
        map_path="m.json",
        source_roots=("lib",),
        test_paths=("t/**",),
        test_file_globs=("t_*.py",),
        full_paths=("x",),
        always_paths=("t/meta",),
        inert_paths=("y",),
        default_base="main",
        new_source_is_full=True,
        run_args=("-q",),
    )


@pytest.mark.parametrize(
    ("declared", "message"),
    [
        ({"unknown": {}}, r"\[unknown\] is not a table"),
        ({"map": "x"}, r"\[map\] is not a table"),
        ({"select": {"ful": []}}, r"\[select\] has unknown keys \['ful'\]"),
        ({"map": {"path": 3}}, r"\[map\] `path` must be a str"),
        ({"select": {"full": "x"}}, r"\[select\] `full` must be a list of strings"),
        ({"select": {"full": [1]}}, r"\[select\] `full` must be a list of strings"),
        ({"select": {"new_source_is_full": "yes"}}, r"must be a bool"),
    ],
)
def test_a_malformed_policy_is_refused_not_weakened(declared: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ImpactConfigLoader.parse(declared)


@pytest.mark.skipif(
    not (ROOT / ImpactMapSupport.CONFIG_FILE).is_file(), reason="the repository policy is absent"
)
def test_the_repositorys_own_policy_parses_and_its_always_paths_exist() -> None:
    config = ImpactConfigLoader.load(ROOT / ImpactMapSupport.CONFIG_FILE)
    assert config.always_paths and all((ROOT / path).exists() for path in config.always_paths)
    assert ".github/**" in config.full_paths and "**/conftest.py" in config.full_paths
    assert config.map_path == ".vibey/test-impact.json"


# ------------------------------------------------------------------ the map file


def test_a_map_round_trips_through_the_file_atomically(tmp_path: Path) -> None:
    store = ImpactMapStore()
    path = tmp_path / ".vibey" / "map.json"
    store.write(MAP, path)
    assert store.load(path) == MAP
    assert not path.with_name("map.json.tmp").exists()
    assert path.read_text(encoding="utf-8").endswith("\n")


def test_a_missing_map_names_the_command_that_builds_it(tmp_path: Path) -> None:
    with pytest.raises(ImpactMapError, match="vibey-gh test-impact build"):
        ImpactMapStore().load(tmp_path / "none.json")


def test_an_unreadable_map_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    for path in (broken, tmp_path):  # a file that is not JSON, and a directory
        with pytest.raises(ImpactMapError, match="cannot be read"):
            ImpactMapStore().load(path)


GOOD = {
    "schema": 1,
    "commit": "c",
    "dirty": False,
    "built_at": "t",
    "sources": {},
    "imports": {},
    "pytest_returncode": 0,
}


@pytest.mark.parametrize(
    "document",
    [
        [],
        {"schema": 99},
        {"schema": 1},
        {**GOOD, "commit": ""},
        {**GOOD, "sources": {"a": "b"}},
        {**GOOD, "sources": {"a": [1]}},
        {**GOOD, "pytest_returncode": "x"},
    ],
)
def test_a_map_of_another_shape_is_refused(tmp_path: Path, document: object) -> None:
    path = tmp_path / "map.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ImpactMapError, match="schema 1|malformed"):
        ImpactMapStore().load(path)


def test_the_map_knows_what_either_half_names() -> None:
    assert MAP.known("src/p/a.py") and MAP.known("src/p/b.py") and not MAP.known("src/p/c.py")
    assert MAP.tests_for("src/p/a.py") == ("tests/test_a.py", "tests/test_b.py")
    assert MAP.tests_for("src/p/b.py") == ("tests/test_b.py",)
    assert MAP.tests_for("src/p/none.py") == ()


def test_the_store_satisfies_its_port() -> None:
    assert isinstance(ImpactMapStore(), ImpactMapStoreInterface)


# ------------------------------------------------------------------ the coverage data


def coverage_db(path: Path, rows: list[tuple[str, str, str]], *, version: int | None = 7) -> Path:
    """A data file with coverage.py's tables; `rows` are (file, context, `arc` | `line_bits`)."""
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE coverage_schema (version integer);"
        "CREATE TABLE file (id integer primary key, path text unique);"
        "CREATE TABLE context (id integer primary key, context text unique);"
        "CREATE TABLE arc (file_id integer, context_id integer, fromno integer, tono integer);"
        "CREATE TABLE line_bits (file_id integer, context_id integer, numbits blob);"
    )
    if version is not None:
        connection.execute("INSERT INTO coverage_schema VALUES (?)", (version,))
    for name, context, table in rows:
        connection.execute("INSERT OR IGNORE INTO file (path) VALUES (?)", (name,))
        connection.execute("INSERT OR IGNORE INTO context (context) VALUES (?)", (context,))
        file_id = connection.execute("SELECT id FROM file WHERE path = ?", (name,)).fetchone()[0]
        context_id = connection.execute(
            "SELECT id FROM context WHERE context = ?", (context,)
        ).fetchone()[0]
        if table == "arc":
            connection.execute("INSERT INTO arc VALUES (?, ?, 1, 2)", (file_id, context_id))
        else:
            connection.execute("INSERT INTO line_bits VALUES (?, ?, x'00')", (file_id, context_id))
    connection.commit()
    connection.close()
    return path


def fold(path: Path, root: Path, store: ImpactMapStore | None = None) -> ImpactMap:
    return (store or ImpactMapStore()).from_coverage(
        path, root=root, commit="d" * 40, dirty=True, returncode=1
    )


def test_a_coverage_run_folds_into_source_to_test_files(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    absolute = str(root / "src" / "p" / "a.py")
    db = coverage_db(
        tmp_path / "cov",
        [
            (absolute, "tests/test_a.py::test_one|run", "arc"),
            (absolute, "tests/test_a.py::test_two[x|y]|setup", "arc"),
            (absolute, "tests/test_b.py::test_three|teardown", "line_bits"),
            (absolute, "", "arc"),  # import time: belongs to no test
            ("src/p/rel.py", "tests/test_c.py::test_c|run", "arc"),  # already relative
            (str(tmp_path / "elsewhere" / "x.py"), "tests/test_c.py::test_c|run", "arc"),
        ],
    )
    folded = fold(db, root)
    assert folded.sources == {
        "src/p/a.py": ("tests/test_a.py", "tests/test_b.py"),
        "src/p/rel.py": ("tests/test_c.py",),
    }
    assert folded.commit == "d" * 40 and folded.dirty and folded.pytest_returncode == 1
    assert folded.imports == {} and folded.built_at.endswith("+00:00")


def test_a_context_this_code_does_not_understand_is_refused_not_guessed(tmp_path: Path) -> None:
    db = coverage_db(tmp_path / "cov", [("/r/a.py", "just-a-name|run", "arc")])
    with pytest.raises(ImpactMapError, match="unrecognised coverage context"):
        fold(db, tmp_path)


def test_no_coverage_data_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ImpactMapError, match="left no coverage data"):
        fold(tmp_path / "absent", tmp_path)


@pytest.mark.parametrize("version", [6, 8, None])
def test_a_coverage_schema_this_code_was_not_written_for_is_refused(
    tmp_path: Path, version: int | None
) -> None:
    db = coverage_db(tmp_path / "cov", [], version=version)
    with pytest.raises(ImpactMapError, match="coverage data schema"):
        fold(db, tmp_path)


def test_a_file_that_is_not_a_coverage_database_is_refused(tmp_path: Path) -> None:
    bogus = tmp_path / "cov"
    bogus.write_text("not a database at all, just text" * 10, encoding="utf-8")
    with pytest.raises(ImpactMapError, match="cannot be read"):
        fold(bogus, tmp_path)


# ------------------------------------------------------------------ what the tests import


def test_what_the_test_files_import_by_name_is_in_the_map_too(tmp_path: Path) -> None:
    files = {
        "src/pkg/__init__.py": "",
        "src/pkg/a.py": "",
        "src/pkg/sub/b.py": "",
        "src/pkg/sub/__init__.py": "",
        "tests/test_a.py": "import pkg.a\n",
        "tests/test_b.py": "from pkg.sub import b\nfrom pkg import sub as s\n",
        "tests/test_rel.py": "from . import helper\nimport os\n",
        "tests/test_syntax.py": "def (:\n",
        "tests/helper.py": "import pkg.a\n",
        "other/test_outside.py": "import pkg.a\n",
    }
    db = coverage_db(tmp_path / "cov", [])
    store = ImpactMapStore(view=FakeView(files), config=CONFIG)
    assert fold(db, tmp_path, store).imports == {
        "src/pkg/__init__.py": ("tests/test_b.py",),
        "src/pkg/a.py": ("tests/test_a.py",),
        "src/pkg/sub/__init__.py": ("tests/test_b.py",),
        "src/pkg/sub/b.py": ("tests/test_b.py",),
    }
