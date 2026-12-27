# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one package's gates cover every layer, run on its declared floor and run every static gate.

ADR-0022 said an absorbed package keeps every gate it arrived with, and "a floor nothing runs
on is a claim, not a contract". Back then that was a `tools` matrix with one row per tenant.
ADR-0115 folded the tenants into ONE package and ONE pyproject, so the matrix and its tests are
gone; the principle is not. It now reads as three rules, each derived from the declarations
rather than listed here (ADR-0018):

1. Membership. Every top-level layer directory under src/vibey that holds Python has a mirror
   under tests/ (tests mirror source, ADR-0115), and the pytest `testpaths` reaches all of
   them from one root, so no layer is a package nobody runs a suite for.

2. The floor actually runs. `requires-python` names the oldest interpreter the package
   promises to work on; the jobs that run the suite and the static gates install exactly that
   interpreter, so the promise is tested at its oldest. (Newer interpreters are NOT run since
   the `tools` matrix left: see the report to ADR-0116.)

3. The static gates actually run. A `[tool.mypy]` table means mypy, a root `.importlinter`
   means lint-imports, bandit in the dev extra means bandit, and the per-layer 100% coverage
   floors CLAUDE.md names are each enforced by a `coverage report --fail-under=100`. Each
   must appear in a command a CI job runs. A configured gate nothing runs fails here.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and tests/meta/test_adr_counts.py established the
shape for this directory. The rule is about production code; a collected test function
is the framework's own interface.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
SRC = REPO / "src" / "vibey"
TESTS = REPO / "tests"
FLOOR = re.compile(r">=\s*(\d+\.\d+)")
# CLAUDE.md: four of the layers carry a 100% branch-coverage floor, each its own gate.
FLOORED_LAYERS = ("domain", "application", "infrastructure", "cli")


def _manifest() -> dict[str, Any]:
    with (REPO / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


def _jobs() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    return loaded


def _commands(job: str) -> list[str]:
    """Every shell command a job runs, one entry per step."""
    return [str(step["run"]) for step in _jobs()[job]["steps"] if step.get("run")]


def _all_commands() -> list[str]:
    return [command for job in _jobs() for command in _commands(job)]


def _layers() -> list[str]:
    """Every top-level layer directory of the package that holds at least one Python file."""
    found = sorted(
        path.name
        for path in SRC.iterdir()
        if path.is_dir() and not path.name.startswith("_") and any(path.rglob("*.py"))
    )
    assert found, f"no layers found under {SRC}; the package moved"
    return found


def _requires_python_floor() -> str:
    requires = _manifest()["project"]["requires-python"]
    match = FLOOR.search(requires)
    assert match, f"pyproject.toml declares requires-python {requires!r} with no >= floor"
    return match.group(1)


@pytest.mark.parametrize("layer", _layers())
def test_every_layer_has_a_suite_mirroring_it(layer: str) -> None:
    mirror = TESTS / layer
    # The composition root (`bootstrap`) is tested by tests/test_bootstrap*.py, beside conftest.
    has_suite = (mirror.is_dir() and any(mirror.rglob("test_*.py"))) or any(
        TESTS.glob(f"test_{layer}*.py")
    )
    assert has_suite, (
        f"src/vibey/{layer} holds code but tests/{layer} holds no test: a layer nobody runs a "
        "suite for is a claim, not a gate (ADR-0022, ADR-0115: tests mirror the source tree)."
    )


def test_pytest_reaches_the_whole_suite_from_one_root() -> None:
    testpaths = _manifest()["tool"]["pytest"]["ini_options"]["testpaths"]
    assert testpaths == ["tests"], testpaths


def test_the_suite_runs_in_ci_with_branch_coverage_over_the_whole_package() -> None:
    # The suite is requested from the family's test harness (#736), on a continued line.
    shards = "\n".join(_commands("tests")).replace("\\\n", " ")
    assert re.search(r"(?:pytest|vibey test run)\b.*--cov=vibey\b.*--cov-branch", shards), (
        "the `tests` shards no longer run the suite with `--cov=vibey --cov-branch`: the layer "
        "floors below read their combined data."
    )
    assert "coverage combine" in "\n".join(_commands("gates"))


@pytest.mark.parametrize("layer", FLOORED_LAYERS)
def test_every_floored_layer_has_its_own_100_percent_gate(layer: str) -> None:
    assert (SRC / layer).is_dir(), f"src/vibey/{layer} is gone; update FLOORED_LAYERS"
    gates = "\n".join(_commands("gates"))
    assert re.search(
        rf"coverage report --include='src/vibey/{layer}/\*' --fail-under=100\b", gates
    ), (
        f"the `gates` job has no `coverage report --include='src/vibey/{layer}/*' "
        "--fail-under=100`. CLAUDE.md names a 100% branch floor for this layer."
    )


def test_every_declared_coverage_floor_is_a_hundred_percent() -> None:
    gates = "\n".join(_commands("gates"))
    floors = re.findall(r"coverage report --include='src/vibey/(\w+)/\*' --fail-under=(\d+)", gates)
    assert {layer for layer, _ in floors} >= set(FLOORED_LAYERS)
    assert all(int(under) == 100 for _, under in floors), floors


def test_the_jobs_install_the_floor_interpreter() -> None:
    floor = _requires_python_floor()
    for job in ("lint", "tests", "gates"):
        installed = [
            c for c in _commands(job) + [str(s.get("with", "")) for s in _jobs()[job]["steps"]]
        ]
        text = "\n".join(installed)
        assert f"uv python install {floor}" in text, (
            f"the `{job}` job does not install Python {floor}, the floor pyproject.toml "
            "promises. A floor nothing runs on is a claim, not a contract (ADR-0022)."
        )


def _configured_static_gates() -> list[str]:
    """The static gates the repository's own configuration says it is held to."""
    manifest = _manifest()
    extras = manifest.get("project", {}).get("optional-dependencies", {})
    declared = {
        re.split(r"[\s\[<>=!~;]", requirement, maxsplit=1)[0].lower()
        for requirements in extras.values()
        for requirement in requirements
    }
    gates = []
    if "mypy" in manifest.get("tool", {}):
        gates.append("mypy")
    if (REPO / ".importlinter").is_file():
        gates.append("lint-imports")
    if "bandit" in declared:
        gates.append("bandit")
    return gates


def test_the_package_configures_the_three_static_gates() -> None:
    # If this list shrinks, a gate was dropped from the configuration; say so on purpose.
    assert _configured_static_gates() == ["mypy", "lint-imports", "bandit"]


@pytest.mark.parametrize("gate", ["mypy", "lint-imports", "bandit"])
def test_every_configured_static_gate_is_run(gate: str) -> None:
    assert gate in _configured_static_gates()
    commands = _all_commands()
    assert any(re.search(rf"(?<![\w-]){re.escape(gate)}(?![\w-])", c) for c in commands), (
        f"the repository configures {gate} but no CI job runs it. ADR-0022: a gate the "
        "code arrived with is kept, not declared."
    )
