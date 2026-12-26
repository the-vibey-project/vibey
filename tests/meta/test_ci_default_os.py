# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The installer is smoked on both default operating systems (sub-doctrine 8.h, #501).

The smoke reports and never installs: `scripts/installer_smoke.sh` runs `vibey install
--check` and `vibey doctor`, and accepts exit 0 (ready) or 1 (not ready) from each. A bare
runner is rarely ready, so what it proves is that both commands run on that OS and say so.
"""

from __future__ import annotations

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
