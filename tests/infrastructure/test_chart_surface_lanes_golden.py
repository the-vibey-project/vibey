# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One Deployment per surface lane, rendered only in queue mode (#1017; ADR-0047 §14).

The goldens are read where they can answer; the cases that need other values render the chart,
and are skipped where helm is not installed.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from vibey.domain.engine.models.surface_name import SurfaceName

# Renders with the real helm, so it may reach outside the process.
pytestmark = pytest.mark.integration

DEPLOY = Path(__file__).resolve().parents[2] / "deploy" / "helm"
GOLDEN = DEPLOY / "golden"
PREFIX = "vibey-vibey-surface-"
NAMES = tuple(str(name) for name in SurfaceName)
BUS = ("VIBEY_PG_URL", "VIBEY_BUS_AMQP_URL", "VIBEY_BUS_VHOST", "VIBEY_BUS_PREFIX")
OWN = {
    "tracker": ("VIBEY_TRACKER_",),
    "docs": ("VIBEY_DOCS_",),
    "secrets": ("VIBEY_SECRETS_",),
    "files": ("VIBEY_FILES_",),
    "email": ("VIBEY_EMAIL_",),
    "sms": ("VIBEY_SMS_",),
    "messaging": ("VIBEY_MESSAGING_",),
    "configuration": ("VIBEY_CONFIG_STORE_",),
    "cache": ("VIBEY_CACHE_",),
    "blob": ("VIBEY_BLOB_",),
    "siem": ("VIBEY_SIEM_",),
}


def _parse(text: str) -> list[dict[str, Any]]:
    return [document for document in yaml.safe_load_all(text) if document]


def _documents(profile: str) -> list[dict[str, Any]]:
    return _parse((GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8"))


def _lanes(documents: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        d["metadata"]["name"].removeprefix(PREFIX): d
        for d in documents
        if d["kind"] == "Deployment" and d["metadata"]["name"].startswith(PREFIX)
    }


def _worker(documents: list[dict[str, Any]]) -> dict[str, Any]:
    (found,) = [
        d
        for d in documents
        if d["kind"] == "Deployment" and d["metadata"]["name"] == "vibey-vibey-worker"
    ]
    pod: dict[str, Any] = found["spec"]["template"]["spec"]
    return pod


def _env(pod: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["name"]: entry for entry in pod["containers"][0]["env"]}


def _template(*args: str) -> subprocess.CompletedProcess[str]:
    helm = shutil.which("helm")
    if helm is None:
        pytest.skip("helm is not installed")
    return subprocess.run(
        [helm, "template", "vibey", str(DEPLOY / "vibey"), "--namespace", "vibey", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_queue_mode_renders_eleven_single_replica_lanes() -> None:
    documents = _documents("surface-lanes")
    lanes = _lanes(documents)

    assert sorted(lanes) == sorted(NAMES)
    assert len(lanes) == 11
    for name, lane in lanes.items():
        spec = lane["spec"]
        pod = spec["template"]["spec"]
        assert (spec["replicas"], spec["strategy"]) == (1, {"type": "Recreate"})
        assert spec["selector"]["matchLabels"]["app.kubernetes.io/component"] == f"surface-{name}"
        assert pod["containers"][0]["args"] == ["surface", "serve", name]
        assert "ports" not in pod["containers"][0]
        assert [c["name"] for c in pod["initContainers"]] == [
            "wait-for-postgres",
            "wait-for-rabbitmq",
        ]
    assert not [
        d for d in documents if d["kind"] == "Service" and d["metadata"]["name"].startswith(PREFIX)
    ]


def test_each_lane_holds_only_its_own_credentials() -> None:
    for name, lane in _lanes(_documents("surface-lanes")).items():
        env = _env(lane["spec"]["template"]["spec"])
        assert env["VIBEY_SURFACES_TRANSPORT"]["value"] == "queue"
        assert set(BUS) <= set(env)
        rest = set(env) - set(BUS) - {"VIBEY_SURFACES_TRANSPORT"}
        assert rest, name
        assert all(variable.startswith(OWN[name]) for variable in rest), (name, rest)


def test_the_queue_mode_worker_holds_no_surface_credential() -> None:
    env = _env(_worker(_documents("surface-lanes")))
    prefixes = tuple(prefix for owned in OWN.values() for prefix in owned)

    held = {variable for variable in env if variable.startswith(prefixes)}
    assert held == {"VIBEY_MESSAGING_ROOM_ID"}
    assert env["VIBEY_SURFACES_TRANSPORT"]["value"] == "queue"
    assert "VIBEY_BUS_AMQP_URL" in env
    assert "VIBEY_BUS_PASSWORD" in env
    # The reaper's thresholds are the worker's own, whichever transport the surfaces use.
    assert "VIBEY_QUEUE_REAP_ENABLED" in env


def test_the_queue_mode_worker_waits_for_the_broker() -> None:
    names = [c["name"] for c in _worker(_documents("surface-lanes"))["initContainers"]]

    assert "wait-for-rabbitmq" in names


def test_queue_is_the_chart_s_default() -> None:
    documents = _documents("default")

    assert sorted(_lanes(documents)) == sorted(NAMES)
    assert _env(_worker(documents))["VIBEY_SURFACES_TRANSPORT"]["value"] == "queue"


def _operator(documents: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    (found,) = [
        d["spec"]["template"]["spec"]
        for d in documents
        if d["kind"] == "Deployment" and d["metadata"]["name"].endswith("-operator")
    ]
    return _env(found)


def test_the_operator_follows_the_transport_and_has_the_broker_url_in_queue_mode() -> None:
    queued = _operator(_documents("default"))
    assert queued["VIBEY_SURFACES_TRANSPORT"]["value"] == "queue"
    assert "secretKeyRef" in queued["VIBEY_BUS_AMQP_URL"]["valueFrom"]

    result = _template("--set", "surfaceLanes.transport=direct")
    assert result.returncode == 0, result.stderr
    direct = _operator(_parse(result.stdout))
    assert direct["VIBEY_SURFACES_TRANSPORT"]["value"] == "direct"
    assert "VIBEY_BUS_AMQP_URL" not in direct


def test_direct_mode_renders_no_lane() -> None:
    result = _template("--set", "surfaceLanes.transport=direct")
    assert result.returncode == 0, result.stderr
    documents = _parse(result.stdout)

    assert _lanes(documents) == {}
    worker = _worker(documents)
    assert _env(worker)["VIBEY_SURFACES_TRANSPORT"]["value"] == "direct"
    assert [c["name"] for c in worker["initContainers"]] == ["wait-for-postgres", "migrate"]


def test_a_disabled_lane_is_not_rendered() -> None:
    result = _template(
        "--set", "surfaceLanes.transport=queue", "--set", "surfaceLanes.lanes.sms.enabled=false"
    )

    assert result.returncode == 0, result.stderr
    assert sorted(_lanes(_parse(result.stdout))) == sorted(set(NAMES) - {"sms"})


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("--set", "surfaceLanes.transport=quueue"), "surfaceLanes.transport"),
        (
            (
                "--set",
                "surfaceLanes.transport=queue",
                "--set",
                "broker.enabled=false",
                "--set",
                "surfaces.plane.enabled=false",
            ),
            "need a broker",
        ),
    ],
)
def test_a_render_that_could_not_run_is_refused(args: tuple[str, ...], message: str) -> None:
    result = _template(*args)

    assert result.returncode != 0
    assert message in result.stderr


def _surfaces(documents: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Each `VibeySurface`'s component Deployments, keyed by its `spec.surface`."""
    return {
        d["spec"]["surface"]: [component["deployment"] for component in d["spec"]["components"]]
        for d in documents
        if d["kind"] == "VibeySurface"
    }


# The one surface the chart and the surface names spell differently.
RESOURCE_NAMES = {"configuration": "configstore"}


def test_each_laned_surface_lists_its_lane_as_a_component() -> None:
    surfaces = _surfaces(_documents("surface-lanes"))
    for name in NAMES:
        components = surfaces[RESOURCE_NAMES.get(name, name)]
        assert components[-1] == f"{PREFIX}{name}", components
        assert len(components) > 1, f"{name} lists its lane and no server"


def test_the_bus_surface_lists_no_lane() -> None:
    components = _surfaces(_documents("surface-lanes"))["bus"]
    assert not [c for c in components if c.startswith(PREFIX)], components


def test_a_disabled_lane_is_not_a_component() -> None:
    rendered = _template(
        "--set",
        "surfaceLanes.transport=queue",
        "--set",
        "surfaceLanes.lanes.blob.enabled=false",
    )
    assert rendered.returncode == 0, rendered.stderr
    surfaces = _surfaces(_parse(rendered.stdout))
    assert not [c for c in surfaces["blob"] if c.startswith(PREFIX)]
    assert surfaces["cache"][-1] == f"{PREFIX}cache"
