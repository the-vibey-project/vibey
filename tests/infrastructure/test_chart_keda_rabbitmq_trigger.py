# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The RabbitMQ scaler watches the worker's own project queue, and only the worker (#378)."""

from pathlib import Path
from typing import Any
from uuid import UUID

import yaml

from vibey.domain.engine.services.queue_names import QueueNames

GOLDEN = Path(__file__).resolve().parents[2] / "deploy" / "helm" / "golden"
PROJECT = UUID("6f1c2a4e-0000-4000-8000-000000000000")


def _documents(profile: str) -> list[dict[str, Any]]:
    return [d for d in yaml.safe_load_all((GOLDEN / f"{profile}.yaml").read_text()) if d]


def _of_kind(profile: str, kind: str) -> dict[str, Any]:
    (found,) = [d for d in _documents(profile) if d["kind"] == kind]
    return found


def _trigger() -> dict[str, Any]:
    (trigger,) = _of_kind("keda-rabbitmq", "ScaledObject")["spec"]["triggers"]
    return trigger


def test_queue_name_is_the_projects_queue() -> None:
    assert _trigger()["metadata"]["queueName"] == QueueNames("vibey").project_queue(PROJECT)


def test_counts_in_flight_work() -> None:
    assert _trigger()["metadata"]["excludeUnacknowledged"] == "false"


def test_value_is_the_worker_parallelism() -> None:
    values = yaml.safe_load((GOLDEN.parent / "vibey" / "values.yaml").read_text())

    assert _trigger()["metadata"]["value"] == str(values["worker"]["parallelism"])


def test_authentication_uses_the_qualified_keda_host() -> None:
    authentication = _of_kind("keda-rabbitmq", "TriggerAuthentication")

    assert _trigger()["authenticationRef"]["name"] == authentication["metadata"]["name"]
    assert authentication["spec"]["secretTargetRef"] == [
        {"parameter": "host", "name": "vibey-vibey-rabbitmq", "key": "keda-host"}
    ]


def test_scaled_object_targets_only_the_worker() -> None:
    for profile in ("keda-latest", "keda-project", "keda-rabbitmq"):
        scaled = _of_kind(profile, "ScaledObject")
        assert scaled["spec"]["scaleTargetRef"]["name"] == "vibey-vibey-worker"
