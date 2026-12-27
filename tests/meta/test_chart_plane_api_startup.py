# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Plane's API is given time to start on a slow cluster.

Its port opens only after the migrator has run, which waits for PostgreSQL. A liveness probe
that fires first restarts a pod that was only waiting, and the Deployment's default ten
minutes can end before a cold cluster has migrated, which fails the whole install.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "deploy" / "helm" / "golden" / "default.yaml"
# What `cluster-smoke` gives `helm install --wait`: a longer rollout deadline could not be used.
HELM_WAIT_SECONDS = 1200
DEFAULT_PROGRESS_DEADLINE_SECONDS = 600


def _plane_api_deployment() -> str:
    return next(
        document
        for document in GOLDEN.read_text().split("\n---\n")
        if "kind: Deployment" in document and "name: vibey-vibey-plane-api\n" in document
    )


def _number(document: str, key: str) -> int:
    return next(
        int(line.split(": ", 1)[1])
        for line in document.splitlines()
        if line.strip().startswith(f"{key}: ")
    )


def test_the_rollout_outlasts_a_slow_cold_start() -> None:
    deadline = _number(_plane_api_deployment(), "progressDeadlineSeconds")

    assert DEFAULT_PROGRESS_DEADLINE_SECONDS < deadline <= HELM_WAIT_SECONDS


def test_liveness_waits_for_the_port_to_open() -> None:
    document = _plane_api_deployment()
    assert "startupProbe:\n" in document, "liveness would kill the pod while it waits"
    probe = document.split("startupProbe:\n")[1].split("livenessProbe:")[0]
    budget = _number(probe, "periodSeconds") * _number(probe, "failureThreshold")

    assert "port: 8000" in probe
    assert (
        DEFAULT_PROGRESS_DEADLINE_SECONDS <= budget < _number(document, "progressDeadlineSeconds")
    )


def test_the_installs_wait_is_the_one_this_test_assumes() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()

    assert f"--wait --timeout {HELM_WAIT_SECONDS // 60}m" in workflow
