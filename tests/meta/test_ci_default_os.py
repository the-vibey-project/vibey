# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every change is proven on both default operating systems (sub-doctrine 8.h).

The installer is smoked on both (#501), and the gates run on both (#500, #502): the static
gates of `lint`, the suite of `tests` and the floors, bandit and pip-audit of `gates`. The
suite runs in shards and each OS's `gates` job only combines its coverage, so "the same steps
as `gates`" is held as the same `run` text of every `Gate` step and of the suite. Each suite
has a PostgreSQL (the operator's decision of 2026-12-26).

The smoke reports and never installs: `scripts/installer_smoke.sh` runs `vibey install
--check` and `vibey doctor`, and accepts exit 0 (ready) or 1 (not ready) from each. A bare
runner is rarely ready, so what it proves is that both commands run on that OS and say so.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SMOKE = REPO / "scripts" / "installer_smoke.sh"
ARCH = "installer-smoke-arch"
MACOS = "installer-smoke-macos"


def _jobs() -> dict[str, Any]:
    return yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text())["jobs"]


def _runs(job: dict[str, Any]) -> str:
    return "\n".join(step.get("run", "") for step in job["steps"])


def _gate_runs(job: dict[str, Any]) -> list[str]:
    """The `run` of every `Gate` step, and of the suite, in order."""
    return [
        step["run"]
        for step in job["steps"]
        if step.get("name", "").startswith("Gate ")
        or step.get("name") == "Run test suite with coverage"
    ]


def _names(job: dict[str, Any]) -> list[str]:
    return [step.get("name", step.get("uses", "")) for step in job["steps"]]


OS_SWEEPS = {"arch": "Arch Linux", "macos": "macOS"}


@pytest.mark.parametrize("os_id", OS_SWEEPS)
def test_the_os_gates_mirror_the_ubuntu_gates(os_id: str) -> None:
    jobs = _jobs()
    ubuntu = _gate_runs(jobs["lint"]) + _gate_runs(jobs["gates"])

    assert ubuntu
    assert _gate_runs(jobs[f"gates-{os_id}"]) == ubuntu
    assert _gate_runs(jobs[f"tests-{os_id}"]) == _gate_runs(jobs["tests"])


@pytest.mark.parametrize("os_id", OS_SWEEPS)
def test_the_os_gates_never_narrow_and_never_skip_a_step(os_id: str) -> None:
    jobs = _jobs()

    for job in (jobs[f"tests-{os_id}"], jobs[f"gates-{os_id}"]):
        assert "narrow" not in job["if"]
        assert not [step for step in job["steps"] if "if" in step]


@pytest.mark.parametrize("os_id", OS_SWEEPS)
def test_a_failed_shard_turns_the_os_check_red(os_id: str) -> None:
    job = _jobs()[f"gates-{os_id}"]
    first = job["steps"][0]

    assert f"tests-{os_id}" in job["needs"]
    assert job["if"].startswith("${{ !cancelled()")
    assert first["env"]["TESTS_RESULT"] == f"${{{{ needs.tests-{os_id}.result }}}}"
    assert "exit 1" in first["run"]


@pytest.mark.parametrize(("os_id", "label"), OS_SWEEPS.items())
def test_each_os_check_has_its_own_name_and_coverage(os_id: str, label: str) -> None:
    jobs = _jobs()

    # A feature-level run publishes under another name, so it can satisfy no ruleset.
    assert jobs[f"gates-{os_id}"]["name"] == (
        f"${{{{ needs.plan.outputs.level == 'feature' && 'gates ({label}, feature)'"
        f" || 'gates ({label})' }}}}"
    )
    upload = jobs[f"tests-{os_id}"]["steps"][-1]["with"]["name"]
    assert upload.startswith(f"coverage-{os_id}-")
    fetched = [
        step["with"]["pattern"]
        for step in jobs[f"gates-{os_id}"]["steps"]
        if "pattern" in step.get("with", {})
    ]
    assert fetched == [f"coverage-{os_id}-*"]


def test_the_arch_gates_run_in_the_arch_container_as_an_ordinary_user() -> None:
    jobs = _jobs()

    for name in ("tests-arch", "gates-arch"):
        job = jobs[name]
        container = job["container"]
        image = container["image"] if isinstance(container, dict) else container
        assert image.startswith("archlinux:"), name
        assert job["defaults"]["run"]["shell"].startswith("runuser -u ci "), name
        assert "An unprivileged user for the suite" in _names(job), name
    postgres = jobs["tests-arch"]["services"]["postgres"]
    assert postgres["image"].startswith("postgres:17@sha256:")
    assert postgres["env"]["POSTGRES_HOST_AUTH_METHOD"] == "scram-sha-256"
    # Dotted, so the preflight's `dsn-host` check reads it as resolving beyond one namespace.
    assert "--network-alias postgres.ci.test" in postgres["options"]
    assert "@postgres.ci.test:5432/" in jobs["tests-arch"]["env"]["VIBEY_TEST_DATABASE_URL"]


def test_the_arch_suite_has_a_reaping_init_and_the_tools_the_ubuntu_runner_ships() -> None:
    job = _jobs()["tests-arch"]

    # GitHub's job container runs `tail` as PID 1, which leaves killed orphans as zombies.
    assert "--init" in job["container"]["options"].split()
    (install,) = [line for line in _runs(job).splitlines() if "pacman -Syu" in line]
    assert {"jq", "sudo", "postgresql-libs"} <= set(install.split())


def test_the_macos_gates_run_on_macos_with_their_own_postgres() -> None:
    jobs = _jobs()

    for name in ("tests-macos", "gates-macos"):
        job = jobs[name]
        assert job["runs-on"] == "macos-latest", name
        assert "services" not in job, name
        assert "container" not in job, name
    server = "\n".join(step.get("run", "") for step in jobs["tests-macos"]["steps"])
    assert "brew install postgresql@17" in server
    assert "--auth=scram-sha-256" in server
    assert "@localhost:5432/" in jobs["tests-macos"]["env"]["VIBEY_TEST_DATABASE_URL"]


@pytest.mark.parametrize("os_id", OS_SWEEPS)
def test_the_os_gates_set_up_what_the_typescript_gate_needs(os_id: str) -> None:
    for name in (f"tests-{os_id}", f"gates-{os_id}"):
        job = _jobs()[name]
        names = _names(job)
        checkout = next(
            s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")
        )
        assert checkout["with"]["fetch-depth"] == 0, name
        assert any(n.startswith("actions/setup-node@") for n in names), name
        assert "Install the TypeScript compiler" in names, name


def test_both_rulesets_require_the_default_os_gates() -> None:
    rulesets = tomllib.loads((REPO / ".vibey-gh.toml").read_text(encoding="utf-8"))["rulesets"]
    jobs = _jobs()

    for ruleset in ("integration", "release"):
        required = rulesets[ruleset]["required_checks"]
        # In addition to what was required, never instead of it.
        assert {"gates", "Lint and static gates", "No skip markers"} <= set(required), ruleset
        for os_id, label in OS_SWEEPS.items():
            name = f"gates ({label})"
            assert name in required, f"{ruleset} does not require {name!r}"
            # The job publishes exactly this name on every run a ruleset judges.
            assert jobs[f"gates-{os_id}"]["name"].endswith(f"|| '{name}' }}}}"), os_id


def test_the_installer_is_smoked_on_both_default_oses() -> None:
    jobs = _jobs()

    assert jobs[ARCH]["container"].startswith("archlinux:")
    assert jobs[MACOS]["runs-on"].startswith("macos-")
    assert "container" not in jobs[MACOS]
    for name in (ARCH, MACOS):
        assert "sh scripts/installer_smoke.sh" in _runs(jobs[name]), name
    assert "pacman -Syu --noconfirm --needed git uv" in _runs(jobs[ARCH])


@pytest.mark.parametrize("command", ["install --check", "doctor"])
def test_the_smoke_treats_only_exit_zero_or_one_as_a_report(command: str) -> None:
    text = SMOKE.read_text()

    assert f"report '{command}'" in text
    assert 'case "$code" in\n        0 | 1) ;;' in text
    assert "|| true" not in text


def test_the_smoke_installs_nothing() -> None:
    commands = [line for line in SMOKE.read_text().splitlines() if not line.startswith("#")]

    assert not [line for line in commands if "install" in line and "--check" not in line]
