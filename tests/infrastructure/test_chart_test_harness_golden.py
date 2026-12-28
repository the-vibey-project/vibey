# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One test-harness Deployment per cluster, off by default (#746; sub-doctrine 8.e).

The golden is read where it can answer, so those tests need no helm; the cases that need
other values render the chart, live in the integration tier, and are skipped without helm.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

DEPLOY = Path(__file__).resolve().parents[2] / "deploy" / "helm"
GOLDEN = DEPLOY / "golden"
NAME = "vibey-vibey-test-harness"
ON = ("--set", "testHarness.enabled=true")
LABEL = {"vibey.dev/worktrees": "vibey"}


def _harness() -> dict[str, Any]:
    text = (GOLDEN / "test-harness.yaml").read_text(encoding="utf-8")
    (found,) = [d for d in yaml.safe_load_all(text) if d]
    assert (found["kind"], found["metadata"]["name"]) == ("Deployment", NAME)
    return found


def test_loop_services_route_their_engines_when_enabled() -> None:
    text = (GOLDEN / "test-harness-loop-services.yaml").read_text(encoding="utf-8")
    containers = [
        d["spec"]["template"]["spec"]["containers"][0] for d in yaml.safe_load_all(text) if d
    ]
    expected = {
        "VIBEY_HARNESS_ROUTE": "queue",
        "VIBEY_HARNESS_WAIT_SECONDS": "110",
        "VIBEY_HARNESS_BACKEND": "rabbitmq",
        "VIBEY_HARNESS_INSTANCE": "cluster",
        "VIBEY_HARNESS_STATE_DIR": "/work/.vibey-test-harness",
    }

    assert len(containers) == 2  # the sovereign router and its one seat host
    for container in containers:
        env = _env(container)
        assert {name: env[name]["value"] for name in expected} == expected


def _env(container: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["name"]: entry for entry in container["env"]}


def _render(*args: str) -> subprocess.CompletedProcess[str]:
    helm = shutil.which("helm")
    if helm is None:
        pytest.skip("helm is not installed")
    return subprocess.run(
        [helm, "template", "vibey", str(DEPLOY / "vibey"), "--namespace", "vibey", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _deployments(*args: str) -> dict[str, dict[str, Any]]:
    result = _render(*args)
    assert result.returncode == 0, result.stderr
    return {
        d["metadata"]["name"]: d["spec"]
        for d in yaml.safe_load_all(result.stdout)
        if d and d["kind"] == "Deployment"
    }


def test_one_recreated_replica_serving_the_cluster_queue() -> None:
    spec = _harness()["spec"]
    (container,) = spec["template"]["spec"]["containers"]
    env = _env(container)

    assert (spec["replicas"], spec["strategy"]) == (1, {"type": "Recreate"})
    # The image's entrypoint is already `vibey`.
    assert container["args"] == ["test-harness", "serve"]
    assert spec["template"]["spec"]["terminationGracePeriodSeconds"] == 3660
    assert env["VIBEY_HARNESS_BACKEND"]["value"] == "rabbitmq"
    assert env["VIBEY_HARNESS_INSTANCE"]["value"] == "cluster"
    assert env["VIBEY_HARNESS_STATE_DIR"]["value"] == "/work/.vibey-test-harness"
    assert env["VIBEY_HARNESS_ROOT"]["value"] == "/work"
    assert env["VIBEY_BUS_AMQP_URL"]["valueFrom"]["secretKeyRef"] == {
        "name": "vibey-vibey-rabbitmq",
        "key": "amqp-url",
    }
    assert "VIBEY_TEST_DATABASE_URL" not in env
    assert "VIBEY_PG_URL" not in env


def test_it_mounts_the_worktrees_beside_the_worker() -> None:
    template = _harness()["spec"]["template"]
    pod = template["spec"]
    (container,) = pod["containers"]

    assert container["volumeMounts"] == [{"name": "worktrees", "mountPath": "/work"}]
    assert pod["volumes"] == [
        {"name": "worktrees", "persistentVolumeClaim": {"claimName": "vibey-vibey-worktrees"}}
    ]
    assert template["metadata"]["labels"].items() >= LABEL.items()
    (term,) = pod["affinity"]["podAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    assert term == {
        "labelSelector": {"matchLabels": LABEL},
        "topologyKey": "kubernetes.io/hostname",
    }


@pytest.mark.integration
def test_the_worker_joins_the_volume_only_when_the_harness_is_on() -> None:
    off = _deployments("--set", "testHarness.enabled=false")
    on = _deployments(*ON, "--set", "affinity.podAntiAffinity.x=y")
    worker = on["vibey-vibey-worker"]["template"]

    assert NAME not in off
    assert "vibey.dev/worktrees" not in off["vibey-vibey-worker"]["template"]["metadata"]["labels"]
    assert worker["metadata"]["labels"].items() >= LABEL.items()
    for name in (NAME, "vibey-vibey-worker"):
        affinity = on[name]["template"]["spec"]["affinity"]
        assert affinity["podAntiAffinity"] == {"x": "y"}
        assert affinity["podAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]


@pytest.mark.integration
def test_the_tests_get_their_database_only_when_both_keys_are_named() -> None:
    both = _deployments(
        *ON,
        "--set",
        "testHarness.testDatabase.existingSecret=tests-db",
        "--set",
        "testHarness.testDatabase.key=url",
    )[NAME]
    one = _deployments(*ON, "--set", "testHarness.testDatabase.key=url")[NAME]

    env = _env(both["template"]["spec"]["containers"][0])
    assert env["VIBEY_TEST_DATABASE_URL"]["valueFrom"]["secretKeyRef"] == {
        "name": "tests-db",
        "key": "url",
    }
    assert "VIBEY_TEST_DATABASE_URL" not in _env(one["template"]["spec"]["containers"][0])


@pytest.mark.integration
def test_it_needs_a_broker() -> None:
    # `direct`, so that the surface lanes do not ask for the broker before the harness does.
    result = _render(
        *ON,
        "--set",
        "broker.enabled=false",
        "--set",
        "surfaces.enabled=false",
        "--set",
        "surfaceLanes.transport=direct",
    )

    assert result.returncode != 0
    assert (
        "testHarness needs a broker: set broker.enabled=true or broker.existingSecret"
        in result.stderr
    )


@pytest.mark.integration
def test_a_second_pod_affinity_is_refused() -> None:
    result = _render(*ON, "--set", "affinity.podAffinity.x=y")

    assert result.returncode != 0
    assert "affinity.podAffinity cannot be combined with testHarness" in result.stderr
