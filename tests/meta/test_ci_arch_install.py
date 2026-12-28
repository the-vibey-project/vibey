# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey install --postgres` is proven on a clean Arch container (#1603).

The workflow job runs one script; these tests run that script against a scripted `docker`,
so each way the proof can fail is shown to fail it.
"""

from __future__ import annotations

import json
import os
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "arch_install_proof.sh"
JOB = "arch-install"
URL = "postgresql://vibey_app@localhost:5432/vibey"

DOCKER = """#!/bin/sh
echo "$*" >>"$FAKE/calls.txt"
case "$*" in
    *is-system-running*) echo "${FAKE_BOOT:-degraded}" ;;
    *"install --postgres"*) exit "${FAKE_POSTGRES:-0}" ;;
    *"install --database"*)
        [ -n "${FAKE_NO_URL:-}" ] || echo "  export VIBEY_PG_URL=$FAKE_URL" ;;
    *makepkg*) exit "${FAKE_PACKAGE:-0}" ;;
    *"/usr/bin/vibey doctor"*)
        echo "postgresql      ${FAKE_PACKAGE_STATE:-READY}          v17      detail"
        exit "${FAKE_PACKAGE_DOCTOR:-1}" ;;
    *"vibey doctor"*)
        echo "postgresql      ${FAKE_STATE:-READY}          v17      detail"
        exit "${FAKE_DOCTOR:-1}" ;;
esac
"""


def _prove(tmp_path: Path, **fake: str) -> tuple[int, dict[str, str], str]:
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "docker").write_text(DOCKER, encoding="utf-8")
    (tools / "docker").chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
        "FAKE": str(tmp_path),
        "FAKE_URL": URL,
        "ARCH_WAIT_SECONDS": "0",
        **fake,
    }
    out = tmp_path / "evidence"
    done = subprocess.run(["sh", str(SCRIPT), str(out)], env=env, capture_output=True, text=True)
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    return done.returncode, result, (tmp_path / "calls.txt").read_text(encoding="utf-8")


def _job() -> dict[str, Any]:
    text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["jobs"][JOB]


def test_the_job_runs_the_proof_and_keeps_its_evidence() -> None:
    steps = _job()["steps"]
    assert any(s.get("run") == "sh scripts/arch_install_proof.sh arch-evidence" for s in steps)
    upload = next(s for s in steps if "upload-artifact" in str(s.get("uses", "")))
    assert upload["if"] == "always()"
    assert upload["with"]["path"] == "arch-evidence"


def test_a_clean_install_passes_and_records_each_exit_code(tmp_path: Path) -> None:
    code, result, calls = _prove(tmp_path)

    assert code == 0
    assert result == {
        "image": "archlinux:latest",
        "install_postgres": "0",
        "install_database": "0",
        "doctor": "1",
        "package": "0",
        "package_doctor": "1",
    }
    assert "makepkg -f --noconfirm && sudo pacman -U" in calls
    assert f"env VIBEY_PG_URL={URL} /usr/bin/vibey doctor" in calls
    assert f"env VIBEY_PG_URL={URL} uv run vibey doctor" in calls
    assert "-u vibey" in calls
    assert (tmp_path / "evidence" / "doctor.log").read_text().startswith("postgresql")


@pytest.mark.parametrize(
    "fake",
    [
        {"FAKE_BOOT": "starting"},
        {"FAKE_POSTGRES": "1"},
        {"FAKE_NO_URL": "1"},
        {"FAKE_DOCTOR": "2"},
        {"FAKE_STATE": "NOT READY"},
        {"FAKE_PACKAGE": "1"},
        {"FAKE_PACKAGE_DOCTOR": "2"},
        {"FAKE_PACKAGE_STATE": "NOT READY"},
    ],
)
def test_every_broken_step_fails_the_proof(tmp_path: Path, fake: dict[str, str]) -> None:
    code, _, calls = _prove(tmp_path, **fake)

    assert code != 0
    assert "rm -f vibey-arch-proof" in calls


def test_the_package_links_every_console_script_and_takes_its_version_from_the_tree() -> None:
    pkgbuild = (REPO / "deploy" / "arch" / "PKGBUILD").read_text(encoding="utf-8")
    # makepkg sources a PKGBUILD with bash. Ubuntu's `sh` is dash, which has no arrays.
    done = subprocess.run(
        ["bash", "-c", 'startdir="$1"; . "$1/PKGBUILD"; pkgver', "bash", str(REPO / "deploy/arch")],
        capture_output=True,
        text=True,
        check=True,
    )

    declared = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert done.stdout.strip() == declared["version"]
    assert '["project"]["scripts"]' in pkgbuild
    assert "uv export --frozen" in pkgbuild
