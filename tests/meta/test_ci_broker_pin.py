# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every CI job with a broker runs the chart's image and lets the live tests reach it (#379)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _chart_image() -> str:
    values = yaml.safe_load((ROOT / "deploy/helm/vibey/values.yaml").read_text("utf-8"))
    image = values["surfaces"]["rabbitmq"]["image"]
    return f"{image['repository']}:{image['tag']}@{image['digest']}"


def _broker_jobs() -> dict[str, dict[str, Any]]:
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text("utf-8"))
    return {
        name: job for name, job in workflow["jobs"].items() if "rabbitmq" in job.get("services", {})
    }


def test_some_job_runs_a_broker() -> None:
    assert _broker_jobs()


def test_every_broker_job_runs_the_charts_image_and_names_both_urls() -> None:
    for name, job in _broker_jobs().items():
        service = job["services"]["rabbitmq"]
        assert service["image"] == _chart_image(), name
        assert set(service["ports"]) == {"5672:5672", "15672:15672"}, name
        assert job["env"]["VIBEY_TEST_AMQP_URL"].endswith("@localhost:5672/"), name
        assert job["env"]["VIBEY_TEST_RABBITMQ_URL"] == "http://localhost:15672", name
