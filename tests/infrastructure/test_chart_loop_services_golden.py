# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One router and one seat host per model for each loop, off by default (#377; 8.c).

The goldens are read where they can answer, so those tests need no helm; the cases that need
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
ON = ("--set", "loopServices.sovereignloop.enabled=true")
ROUTER = "vibey-vibey-sovereignloop-router"
SEAT = "vibey-vibey-sovereignloop-seat-gpt-oss-20b"
LABEL = {"vibey.dev/worktrees": "vibey"}


def _golden(name: str) -> dict[str, dict[str, Any]]:
    text = (GOLDEN / f"{name}.yaml").read_text(encoding="utf-8")
    return {
        d["metadata"]["name"]: d["spec"]
        for d in yaml.safe_load_all(text)
        if d and d["kind"] == "Deployment"
    }


def _env(spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["name"]: e for e in spec["template"]["spec"]["containers"][0]["env"]}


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


def test_the_sovereign_loop_is_a_router_and_a_seat_host() -> None:
    specs = _golden("loop-services")
    (router, seat) = (specs[ROUTER], specs[SEAT])

    assert set(specs) == {ROUTER, SEAT}
    for spec in specs.values():
        pod = spec["template"]["spec"]
        assert (spec["replicas"], spec["strategy"]) == (1, {"type": "Recreate"})
        assert [c["name"] for c in pod["initContainers"]] == ["wait-for-rabbitmq"]
        assert pod["containers"][0]["volumeMounts"] == [{"name": "worktrees", "mountPath": "/work"}]
        assert spec["template"]["metadata"]["labels"].items() >= LABEL.items()
        assert "VIBEY_PG_URL" not in _env(spec)
        assert _env(spec)["VIBEY_LOOP_SERVICES_ROOT"]["value"] == "/work"
    assert router["template"]["spec"]["containers"][0]["args"] == [
        *("loop-service", "--loop", "sovereignloop", "--role", "router"),
        *("--seat", "gpt-oss:20b"),
    ]
    assert seat["template"]["spec"]["containers"][0]["args"][-4:] == [
        *("--seat", "gpt-oss:20b", "--capacity", "1")
    ]


def test_the_paid_loop_has_one_seat_host_per_adapter() -> None:
    specs = _golden("loop-services-paidloop")

    assert {name for name in specs if "paidloop" in name} == {
        "vibey-vibey-paidloop-router",
        "vibey-vibey-paidloop-seat-claudeloop",
        "vibey-vibey-paidloop-seat-codexloop",
    }


@pytest.mark.integration
def test_both_loops_are_off_by_default() -> None:
    assert not [name for name in _deployments() if "loop-" in name or name.endswith("router")]


@pytest.mark.integration
def test_a_shared_volume_needs_no_co_location() -> None:
    specs = _deployments(*ON, "--set", "worker.worktrees.accessMode=ReadWriteMany")

    for name in (ROUTER, SEAT, "vibey-vibey-worker"):
        template = specs[name]["template"]
        assert "vibey.dev/worktrees" not in template["metadata"]["labels"]
        assert "affinity" not in template["spec"]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("args", "refusal"),
    [
        (("--set", "loopServices.sovereignloop.replicas=2"), "single instance per model"),
        (("--set", "loopServices.other.enabled=true"), "exactly two loops"),
        ((*ON, "--set", "loopServices.sovereignloop.models={dead}"), "reserved name"),
        ((*ON, "--set", "loopServices.sovereignloop.models={a:1,a-1}"), "share the name"),
        ((*ON, "--set", "affinity.podAffinity.x=y"), "cannot be combined"),
        (
            (
                *ON,
                "--set",
                "broker.enabled=false",
                "--set",
                "surfaces.enabled=false",
                # The harness is on by default and needs a broker too; this is about the loops.
                "--set",
                "testHarness.enabled=false",
                # So do the surface lanes, on by default.
                "--set",
                "surfaceLanes.transport=direct",
            ),
            "loopServices needs a broker",
        ),
    ],
)
def test_what_the_chart_refuses(args: tuple[str, ...], refusal: str) -> None:
    result = _render(*args)

    assert result.returncode != 0
    assert refusal in result.stderr


def test_service_mode_with_ollama_seats_the_sovereign_loop_by_itself() -> None:
    specs = _golden("loop-services-auto")

    assert {ROUTER, SEAT} == set(specs)


@pytest.mark.integration
@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--set", "ollama.enabled=true"),
        ("--set", "engines.invocation=service"),
        (
            "--set",
            "engines.invocation=service",
            "--set",
            "ollama.enabled=true",
            "--set",
            "loopServices.sovereignloop.enabled=false",
        ),
    ],
)
def test_no_loop_renders_without_service_mode_and_ollama_or_when_declined(
    args: tuple[str, ...],
) -> None:
    assert not [name for name in _deployments(*args) if "loop-" in name or "loop-seat" in name]


@pytest.mark.integration
@pytest.mark.parametrize(
    "value",
    ["loopServices.paidloop.enabled=auto", "loopServices.sovereignloop.enabled=sometimes"],
)
def test_an_enabled_value_that_means_nothing_fails_the_render(value: str) -> None:
    result = _render("--set", value)

    assert result.returncode != 0
    assert "loopServices." in result.stderr
