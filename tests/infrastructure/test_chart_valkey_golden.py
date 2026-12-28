# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The chart's cache is Valkey, pinned by digest, under the names the Redis protocol gives
it (#1015; sub-doctrine 8.a)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

GOLDEN = Path(__file__).resolve().parents[2] / "deploy" / "helm" / "golden"
PROFILES = ("default", "ollama")


def _named(profile: str, kind: str, name: str) -> dict[str, Any]:
    documents = yaml.safe_load_all((GOLDEN / f"{profile}.yaml").read_text(encoding="utf-8"))
    (found,) = [d for d in documents if d and d["kind"] == kind and d["metadata"]["name"] == name]
    return found


@pytest.mark.parametrize("profile", PROFILES)
def test_the_cache_runs_a_pinned_valkey_image(profile: str) -> None:
    deployment = _named(profile, "Deployment", "vibey-vibey-redis")
    (container,) = deployment["spec"]["template"]["spec"]["containers"]

    assert re.fullmatch(r"valkey/valkey:9\.1-alpine@sha256:[0-9a-f]{64}", container["image"])


@pytest.mark.parametrize("profile", PROFILES)
def test_the_cache_keeps_its_names_and_port(profile: str) -> None:
    service = _named(profile, "Service", "vibey-vibey-redis")

    assert [port["port"] for port in service["spec"]["ports"]] == [6379]


@pytest.mark.parametrize("profile", PROFILES)
def test_the_cache_lane_reads_the_unchanged_cache_url(profile: str) -> None:
    # The surfaces are reached through their lanes by default, so the lane holds the address.
    lane = _named(profile, "Deployment", "vibey-vibey-surface-cache")
    (container,) = lane["spec"]["template"]["spec"]["containers"]
    env = {entry["name"]: entry.get("value") for entry in container["env"]}

    assert env["VIBEY_CACHE_URL"].startswith("redis://vibey-vibey-redis.")
    assert env["VIBEY_CACHE_URL"].endswith(":6379/0")
