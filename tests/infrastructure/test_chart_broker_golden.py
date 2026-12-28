# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The broker is core infrastructure of the chart, not a surface (#376; ADR-0044 §15).

The goldens are what `helm template` renders (deploy/helm/golden/render.sh keeps them honest
in CI), so they are read here rather than rendered: this needs no helm.
"""

from pathlib import Path
from typing import Any

import yaml

GOLDEN = Path(__file__).resolve().parents[2] / "deploy" / "helm" / "golden"
BROKER = "vibey-vibey-rabbitmq"
HOST = f"{BROKER}.vibey.svc.cluster.local"


def _documents(profile: str) -> list[dict[str, Any]]:
    text = (GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8")
    return [document for document in yaml.safe_load_all(text) if document]


def _named(profile: str, kind: str, name: str) -> dict[str, Any]:
    (found,) = [
        d for d in _documents(profile) if d["kind"] == kind and d["metadata"]["name"] == name
    ]
    return found


def _worker(profile: str) -> dict[str, Any]:
    spec: dict[str, Any] = _named(profile, "Deployment", "vibey-vibey-worker")["spec"]
    pod: dict[str, Any] = spec["template"]["spec"]
    return pod


def _env(container: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["name"]: entry for entry in container["env"]}


def _bus_surfaces(profile: str) -> list[str]:
    return [
        d["metadata"]["name"]
        for d in _documents(profile)
        if d["kind"] == "VibeySurface" and d["spec"]["surface"] == "bus"
    ]


def test_broker_renders_with_surfaces_off() -> None:
    objects = {(d["kind"], d["metadata"]["name"]) for d in _documents("surfaces-off")}

    assert {
        ("Deployment", BROKER),
        ("Service", BROKER),
        ("Secret", BROKER),
        ("ConfigMap", f"{BROKER}-conf"),
        ("PersistentVolumeClaim", f"{BROKER}-data"),
    } <= objects


def test_broker_secret_carries_qualified_urls() -> None:
    data = _named("default", "Secret", BROKER)["stringData"]

    assert data["amqp-url"] == f"amqp://vibey:rabbitmqpassword@{HOST}:5672/%2F"
    assert data["keda-host"] == f"http://vibey:rabbitmqpassword@{HOST}:15672/"


def test_worker_reads_the_amqp_url_from_the_broker_secret() -> None:
    for profile in ("default", "surfaces-off"):
        env = _env(_worker(profile)["containers"][0])
        assert env["VIBEY_BUS_AMQP_URL"]["valueFrom"]["secretKeyRef"] == {
            "name": BROKER,
            "key": "amqp-url",
        }
        assert env["VIBEY_QUEUE_BACKEND"]["value"] == "postgres"
        assert env["VIBEY_ENGINE_INVOCATION"]["value"] == "subprocess"
        assert env["VIBEY_BUS_VHOST"]["value"] == "/"
        assert env["VIBEY_BUS_PREFIX"]["value"] == "vibey"


def test_consumer_timeout_conf_is_mounted() -> None:
    conf = _named("surfaces-off", "ConfigMap", f"{BROKER}-conf")["data"]
    assert "consumer_timeout = 1800000" in conf["20-vibey-reap.conf"]

    deployment = _named("surfaces-off", "Deployment", BROKER)
    (container,) = deployment["spec"]["template"]["spec"]["containers"]
    paths = [mount["mountPath"] for mount in container["volumeMounts"]]
    assert "/etc/rabbitmq/conf.d/20-vibey-reap.conf" in paths


def test_bus_surface_cr_still_follows_surfaces() -> None:
    assert _bus_surfaces("default") == ["vibey-vibey-bus"]
    assert _bus_surfaces("surfaces-off") == []


def test_the_default_worker_waits_for_the_broker_its_surface_lanes_need() -> None:
    names = [c["name"] for c in _worker("default")["initContainers"]]

    assert names == ["wait-for-postgres", "wait-for-rabbitmq", "migrate"]


def test_a_worker_on_the_broker_waits_for_it() -> None:
    (waiter,) = [
        c for c in _worker("broker-service")["initContainers"] if c["name"] == "wait-for-rabbitmq"
    ]

    assert _env(waiter)["VIBEY_BUS_AMQP_URL"]["valueFrom"]["secretKeyRef"]["name"] == BROKER


def test_an_external_broker_is_read_from_the_named_secret() -> None:
    pod = _worker("broker-external")
    wanted = {"name": "vibey-amqp", "key": "amqp-url"}
    (waiter,) = [c for c in pod["initContainers"] if c["name"] == "wait-for-rabbitmq"]

    for container in (waiter, pod["containers"][0]):
        assert _env(container)["VIBEY_BUS_AMQP_URL"]["valueFrom"]["secretKeyRef"] == wanted
    assert "VIBEY_BUS_URL" not in _env(pod["containers"][0])
