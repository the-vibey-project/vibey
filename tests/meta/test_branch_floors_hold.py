# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The 100% branch floors cannot be emptied from under their gates (#1522, part of #114).

`test_tools_matrix_covers_every_package.py` and `test_gate_ladder.py` already pin the CI steps.
A step still saying `--fail-under=100` measures nothing it was told to leave out, so this pins
the other half: branch coverage is on, the measured source is the package, nothing floored is
omitted or excluded, and every layer but `tui/` (ADR-0023's recorded exemption) has a step.

The checking lives in one function over text and parsed TOML, so the failing cases below feed it
doctored copies without editing a repository file.
"""

from __future__ import annotations

import copy
import tomllib
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src" / "vibey"
UNGATED = {"tui"}
# Programs vibey-gh renders onto adopters' hosts; they run standalone and were never measured.
ALLOWED_OMIT = {"*/vibey/infrastructure/gh/templates/*"}


def _workflow() -> str:
    return (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def _pyproject() -> dict[str, Any]:
    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


def _problems(workflow: str, pyproject: dict[str, Any]) -> list[str]:
    layers = sorted(path.name for path in SRC.iterdir() if (path / "__init__.py").is_file())
    problems = [
        f"{layer} has no 100% coverage step"
        for layer in layers
        if layer not in UNGATED
        and f"coverage report --include='src/vibey/{layer}/*' --fail-under=100\n" not in workflow
    ]
    coverage = pyproject["tool"]["coverage"]
    run = coverage["run"]
    if run.get("branch") is not True:
        problems.append("branch coverage is off")
    if run.get("source") != ["vibey"]:
        problems.append("the measured source is not the vibey package")
    floored = [path for path in SRC.rglob("*.py") if path.relative_to(SRC).parts[0] not in UNGATED]
    for pattern in run.get("omit", []):
        if pattern not in ALLOWED_OMIT and any(fnmatch(str(path), pattern) for path in floored):
            problems.append(f"omit {pattern!r} hides floored code")
    problems += [
        f"[tool.coverage.report] {key} widens suppression"
        for key in ("omit", "exclude_lines", "exclude_also", "partial_branches")
        if key in coverage.get("report", {})
    ]
    return problems


def test_the_floors_hold_over_everything_they_name() -> None:
    assert _problems(_workflow(), _pyproject()) == []


def test_the_ledger_tier_code_is_inside_the_floors() -> None:
    tier = [path for path in SRC.rglob("*.py") if "tier_" in path.name or "ledger" in path.name]
    omitted = _pyproject()["tool"]["coverage"]["run"].get("omit", [])

    assert any("ledger_segment" in path.name for path in tier)
    assert [str(p) for p in tier if any(fnmatch(str(p), pattern) for pattern in omitted)] == []


def test_a_lowered_or_missing_floor_is_reported_by_layer() -> None:
    lowered = _workflow().replace(
        "'src/vibey/cli/*' --fail-under=100", "'src/vibey/cli/*' --fail-under=90"
    )
    missing = _workflow().replace("'src/vibey/domain/*' --fail-under=100", "'x' --fail-under=100")

    assert _problems(lowered, _pyproject()) == ["cli has no 100% coverage step"]
    assert _problems(missing, _pyproject()) == ["domain has no 100% coverage step"]


@pytest.mark.parametrize(
    ("table", "key", "value", "expected"),
    [
        ("run", "branch", False, "branch coverage is off"),
        ("run", "source", ["vibey.domain"], "the measured source is not the vibey package"),
        (
            "run",
            "omit",
            ["*/vibey/infrastructure/engine/services/tier_manager.py"],
            "omit '*/vibey/infrastructure/engine/services/tier_manager.py' hides floored code",
        ),
        (
            "report",
            "exclude_also",
            ["raise"],
            "[tool.coverage.report] exclude_also widens suppression",
        ),
    ],
)
def test_a_hollowed_coverage_configuration_is_reported(
    table: str, key: str, value: object, expected: str
) -> None:
    doctored = copy.deepcopy(_pyproject())
    doctored["tool"]["coverage"].setdefault(table, {})[key] = value

    assert _problems(_workflow(), doctored) == [expected]
