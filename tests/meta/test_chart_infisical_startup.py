# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Infisical is not killed while it migrates.

Its port opens only after the database migrations. A liveness probe that fires first kills
the pod mid-migration, the migration lock stays held, and every restart fails on it until the
install times out. A startup probe holds liveness off until the port is open.
"""

from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[2] / "deploy" / "helm" / "golden" / "default.yaml"
# The Deployment's default `progressDeadlineSeconds`: a longer probe budget could never be used.
PROGRESS_DEADLINE_SECONDS = 600


def _infisical_deployment() -> str:
    return next(
        document
        for document in GOLDEN.read_text().split("\n---\n")
        if "kind: Deployment" in document and "name: vibey-vibey-infisical\n" in document
    )


def test_infisical_has_minutes_to_migrate_before_liveness_can_kill_it() -> None:
    probe = _infisical_deployment().split("startupProbe:\n")[1].split("livenessProbe:")[0]
    settings = dict(line.strip().split(": ", 1) for line in probe.splitlines() if ": " in line)
    budget = int(settings["periodSeconds"]) * int(settings["failureThreshold"])

    assert "port: 8080" in probe
    assert 300 <= budget < PROGRESS_DEADLINE_SECONDS
