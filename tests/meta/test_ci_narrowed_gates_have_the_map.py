# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A job that runs the affected tests holds the map `plan` selected with.

`plan` narrows a pull request after selecting with the restored affected-tests map. `gates` runs on
another runner and selects again; `.vibey/` is gitignored, so without its own restore it finds no
map, answers FULL, and runs the whole suite unsharded until `timeout-minutes` cancels it (PRs 2836
and 2837). The restore takes `plan`'s matched key, never a prefix: develop can save a newer map
between the two jobs, built at a commit the pull request's base does not contain, which answers
FULL again.

Checks are module-level functions: pytest collects functions (ADR-0016 permits it).
"""

from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github/workflows/ci.yml"
MAP_PATH = ".vibey/test-impact.json"


def _jobs() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    return loaded


def _restores(job: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    return [
        (index, step)
        for index, step in enumerate(job["steps"])
        if str(step.get("uses", "")).startswith("actions/cache/restore@")
        and step.get("with", {}).get("path") == MAP_PATH
    ]


def _runs(job: dict[str, Any], command: str) -> list[int]:
    return [i for i, step in enumerate(job.get("steps", ())) if command in step.get("run", "")]


def test_every_job_that_runs_a_selection_restores_the_map_first() -> None:
    runners = {name: job for name, job in _jobs().items() if _runs(job, "--run-selection")}
    assert "gates" in runners
    for name, job in runners.items():
        restores = _restores(job)
        assert restores, f"{name} runs the selection without the map"
        assert restores[0][0] < min(_runs(job, "--run-selection")), name


def test_gates_restores_exactly_the_map_plan_selected_with() -> None:
    jobs = _jobs()
    ((_, planned),) = _restores(jobs["plan"])
    ((_, held),) = _restores(jobs["gates"])
    assert jobs["plan"]["outputs"]["map_key"] == (
        f"${{{{ steps.{planned['id']}.outputs.cache-matched-key }}}}"
    )
    assert held["uses"] == planned["uses"]
    assert held["with"] == {
        "path": MAP_PATH,
        "key": "${{ needs.plan.outputs.map_key }}",
        "fail-on-cache-miss": True,
    }
    assert held["if"] == "needs.plan.outputs.narrow == 'true'"
