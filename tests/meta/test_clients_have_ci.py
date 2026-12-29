# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every client and package with an npm, Python or Cargo manifest is run by CI (ADR-0067)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"
MANIFESTS = ("Cargo.toml", "package.json", "pyproject.toml")


def candidate_directories() -> list[str]:
    """Each directory under clients/ and packages/ that carries its own manifest."""
    found: list[str] = []
    for parent in ("clients", "packages"):
        base = ROOT / parent
        if not base.is_dir():
            continue
        for child in base.iterdir():
            if (
                child.is_dir()
                and not child.name.startswith(".")
                and any((child / name).is_file() for name in MANIFESTS)
            ):
                found.append(child.relative_to(ROOT).as_posix())
    return sorted(found)


def uncovered(jobs: dict[str, Any], directories: list[str]) -> list[str]:
    """The directories no job names anywhere: working directory, run commands or paths."""
    rendered = [yaml.safe_dump(job) for job in jobs.values()]
    return [
        directory for directory in directories if not any(directory in text for text in rendered)
    ]


def unaudited(jobs: dict[str, Any], lockfiles: list[str]) -> list[str]:
    """The Cargo lockfiles no job hands to `cargo audit`: `<client>/[<path>/]Cargo.lock`."""
    missing: list[str] = []
    for lockfile in lockfiles:
        client = "/".join(lockfile.split("/")[:2])
        inside = lockfile.removeprefix(f"{client}/")
        command = "cargo audit" if inside == "Cargo.lock" else f"cargo audit --file {inside}"
        lines = [
            line.strip()
            for job in jobs.values()
            if client in yaml.safe_dump(job)
            for step in job.get("steps", [])
            for line in str(step.get("run", "")).splitlines()
        ]
        if command not in lines:
            missing.append(lockfile)
    return missing


def _jobs() -> dict[str, Any]:
    workflow = yaml.safe_load(CI.read_text(encoding="utf-8"))
    jobs: dict[str, Any] = workflow["jobs"]
    return jobs


def test_there_is_something_to_check() -> None:
    assert {"clients/c", "clients/rust", "clients/typescript"} <= set(candidate_directories())
    jobs = {"j": {"run": "cd clients/covered && npm test"}}
    assert uncovered(jobs, ["clients/covered", "clients/missing"]) == ["clients/missing"]


def test_every_client_and_package_has_a_ci_job() -> None:
    missing = uncovered(_jobs(), candidate_directories())
    assert not missing, f"no CI job runs these: {', '.join(missing)}"


def test_the_checker_notices_a_missing_job() -> None:
    assert uncovered({"x": {"steps": [{"run": "echo hi"}]}}, ["clients/nothing"]) == [
        "clients/nothing"
    ]


def test_every_client_cargo_lockfile_is_audited() -> None:
    lockfiles = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "clients").glob("*/**/Cargo.lock")
        if "target" not in path.parts
    )
    assert "clients/c/generator/Cargo.lock" in lockfiles
    missing = unaudited(_jobs(), lockfiles)
    assert not missing, f"no CI job runs cargo audit on these: {', '.join(missing)}"


def test_the_audit_check_notices_a_missing_lockfile() -> None:
    step = {"working-directory": "clients/a", "run": "cargo audit"}
    lockfiles = ["clients/a/Cargo.lock", "clients/a/tool/Cargo.lock", "clients/b/Cargo.lock"]
    assert unaudited({"j": {"steps": [step]}}, lockfiles) == lockfiles[1:]
