# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A crash-looping pod in cluster-smoke must leave its own log behind.

`describe` gives an exit code and no reason, so a failure dump that prints only the worker's
log cannot say why any other container died.
"""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"


def _diagnostics() -> str:
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["cluster-smoke"]["steps"]
    return str(next(s["run"] for s in steps if s.get("name") == "Diagnostics on failure"))


def test_the_failure_dump_prints_the_previous_log_of_every_restarted_pod() -> None:
    script = _diagnostics()

    assert "restartCount>0" in script
    assert "--previous" in script
