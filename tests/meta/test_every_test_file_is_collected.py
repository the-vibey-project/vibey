# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every test file in the repository sits where some suite actually collects it.

A test file pytest never collects is worse than no test file: it reads like coverage, it
is edited alongside the code it tests, and it goes green on every CI run because CI never
runs it. `docs/plans/qwenstorm-3.0.0/tools/test_lane_publish.py` carried 30 tests of the
storm's check parser that way. The root's `testpaths = ["tests"]` never reached it, no
workflow or hook named it, and it ran only when somebody remembered to run it by hand.

Remembering is the step sub-doctrine 12.e says to stop depending on. Where a step cannot be
made whole, the check that says out loud when it was missed is automated. This is that
check. It names every stray file, so the fix is obvious: move the file into a collected
location, or delete it if it duplicates one.

WHAT COUNTS AS COLLECTED
------------------------
The root's own `testpaths`, and those of any Python project outside `src/` that carries its own
`pyproject.toml` (a client under `clients/`). There is one package and one pyproject now
(ADR-0115): the tenant workspace, with a suite per tenant, is gone, so the root's
`[tool.pytest.ini_options]` is the one source. It is READ from the configuration, and nothing
here is compiled in (12.h), so a moved suite is judged by what it declares. A project that
declares no `testpaths` is collected from its root, which is what pytest does without one.
The file's name must also match the governing `python_files`: a file inside `tests/` that
pytest skips by name never runs either.

Only tracked files are judged, because only tracked files reach CI. Virtualenv and vendored
trees are excluded because they are not this repository's tests.
"""

from __future__ import annotations

import configparser
import fnmatch
import subprocess
import tomllib
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
TEST_FILE = ("test_*.py", "*_test.py")  # pytest's default `python_files`
# Path components that mark a tree as somebody else's code, never this repository's tests.
FOREIGN = {"site-packages", "node_modules", "vendor", "_vendor", "vendored", "venv", ".venv"}
#: Files named like tests that are NOT suites, and why: DATA judged by something other than
#: collection, or library modules whose names are the test harness's vocabulary. An entry that no
#: longer matches a tracked file fails below (12.e).
FIXTURES: tuple[tuple[str, str], ...] = (
    (
        "research/model-quality/tasks/*/*/*",
        "the model-quality corpus: a task's hidden tests MUST fail against its seed, so collecting"
        " them would fail the build; tests/scripts/test_model_quality_corpus.py runs every one"
        " against its seed and its reference solution (MQ_VALIDATE_CORPUS=1)",
    ),
    (
        "plugins/*/scripts/test_*.py",
        "the self-tests a plugin ships beside its calculator (`scripts/bizval.py` and"
        " `scripts/test_bizval.py`): part of the plugin's own content, run by its user from the"
        " plugin's directory on synthetic data with known truth, as the plugin README says; they"
        " need numpy and pandas, which the suite does not install",
    ),
    (
        "src/vibey/domain/engine/*/test_*.py",
        "domain modules that model the test harness (`test_harness`, `test_reuse_policy`, ...) and"
        " the interface modules beside them (ADR-0016): library code, not suites. ADR-0045 and"
        " sub-doctrine 8.e name the vocabulary `Test*`, so the modules do too; one class per"
        " file puts them under models/, contracts/, services/ and services/interfaces/. Their"
        " tests live in tests/domain/",
    ),
    (
        "src/vibey/infrastructure/engine/*/test_harness*.py",
        "the test harness's own infrastructure (its settings, their interface and the error it"
        " raises): library code that carries the harness's `Test*` vocabulary, not suites. Their"
        " tests live in tests/infrastructure/",
    ),
    (
        "src/vibey/infrastructure/gh/models/failing_test.py",
        "the `FailingTest` model (a failing test named in a PR's checks): a value class that is"
        " named after what it holds, not a suite",
    ),
)


def ini_options(project: Path) -> dict | None:
    """A project's pytest settings, from `pyproject.toml` or `pytest.ini`, or None."""
    pyproject = project / "pyproject.toml"
    if pyproject.is_file():
        found = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        options = found.get("tool", {}).get("pytest", {}).get("ini_options")
        if options is not None:
            return options
    ini = project / "pytest.ini"
    if ini.is_file():
        parser = configparser.ConfigParser()
        parser.read(ini, encoding="utf-8")
        if parser.has_section("pytest"):
            return {k: v.split() for k, v in parser.items("pytest")}
    return None


def suites() -> list[tuple[PurePosixPath, list[PurePosixPath], tuple[str, ...]]]:
    """Every suite: its project root, its collected directories, and its file patterns."""
    projects = [ROOT]
    # A Python client outside the workspace that carries its own pyproject runs its own suite, so
    # it is a suite too (none is left since the krypton apps were retired, ADR-0108).
    projects += sorted(p for p in ROOT.glob("clients/*") if (p / "pyproject.toml").is_file())
    out = []
    for project in projects:
        options = ini_options(project) or {}
        base = PurePosixPath(project.relative_to(ROOT).as_posix())
        paths = [base / p for p in options.get("testpaths", [])] or [base]
        patterns = tuple(options.get("python_files", TEST_FILE))
        out.append((base, paths, patterns))
    return out


def tracked_test_files() -> list[PurePosixPath]:
    done = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    # Not a skip: a guard that quietly stops guarding is the failure this file exists for.
    assert done.returncode == 0, f"cannot list tracked files: {done.stderr.strip()}"
    files = [PurePosixPath(p) for p in done.stdout.split("\0") if p]
    return [
        f
        for f in files
        if any(fnmatch.fnmatch(f.name, p) for p in TEST_FILE)
        and not FOREIGN & set(f.parts)
        and not any(part.startswith(".venv") for part in f.parts)
    ]


def governing(
    path: PurePosixPath, all_suites: list[tuple[PurePosixPath, list[PurePosixPath], tuple]]
):
    """The innermost suite whose project contains `path` -- a client's own, before the root's."""
    owners = [s for s in all_suites if s[0] == PurePosixPath(".") or s[0] in path.parents]
    return max(owners, key=lambda s: len(s[0].parts) if s[0] != PurePosixPath(".") else 0)


def strays() -> list[str]:
    all_suites = suites()
    out = []
    for path in tracked_test_files():
        if any(fnmatch.fnmatch(str(path), pattern) for pattern, _ in FIXTURES):
            continue
        _, collected, patterns = governing(path, all_suites)
        inside = any(c == PurePosixPath(".") or c in path.parents for c in collected)
        named = any(fnmatch.fnmatch(path.name, p) for p in patterns)
        if not inside:
            out.append(
                f"{path} -- outside every collected location ({', '.join(map(str, collected))})"
            )
        elif not named:
            out.append(f"{path} -- its name matches none of python_files {list(patterns)}")
    return out


def test_every_test_file_is_collected_by_some_suite() -> None:
    found = strays()
    assert not found, (
        "these test files are never collected, so their tests never run in CI -- move each "
        "into a collected location, or delete it if it duplicates one:\n  " + "\n  ".join(found)
    )


def test_the_guard_sees_the_suites_it_is_meant_to() -> None:
    """If the configuration reading broke, the guard would pass by seeing nothing."""
    all_suites = suites()
    assert (PurePosixPath("."), [PurePosixPath("tests")], TEST_FILE) in all_suites
    assert all_suites[0][0] == PurePosixPath("."), "the root suite was not read"
    assert len(tracked_test_files()) > 100, "the tracked test files were not listed"


def test_a_stray_file_is_reported_by_name(monkeypatch) -> None:
    """The guard itself: a test file outside every suite is named, not counted."""
    stray = PurePosixPath("docs/somewhere/test_forgotten.py")
    real = tracked_test_files()
    monkeypatch.setitem(globals(), "tracked_test_files", lambda: [*real, stray])
    assert any(line.startswith(str(stray)) for line in strays())


def test_every_fixture_exemption_still_matches_a_tracked_test_file() -> None:
    tracked = [str(path) for path in tracked_test_files()]
    unused = [
        pattern
        for pattern, _ in FIXTURES
        if not any(fnmatch.fnmatch(name, pattern) for name in tracked)
    ]
    assert not unused, f"these exemptions match nothing, so delete them: {unused}"
