# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one test that needs a hypervisor. It is skipped unless Lima is installed *and* the
operator opts in, so a green run of the suite says nothing about a real VM: see SECURITY.md."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.infrastructure.engine.models.docker_cli import DockerCli
from vibey.infrastructure.engine.models.vm_config import VmConfig
from vibey.infrastructure.engine.services.host_egress_gate import HostEgressGate
from vibey.infrastructure.engine.services.lima_runtime import LimaRuntime
from vibey.infrastructure.engine.services.vm_engine_launcher import VmEngineLauncher

pytestmark = pytest.mark.skipif(
    shutil.which("limactl") is None or os.environ.get("VIBEY_VM_E2E") != "1",
    reason="needs limactl on PATH and VIBEY_VM_E2E=1 (boots a real VM)",
)


async def test_a_real_vm_runs_a_command_behind_the_gate(tmp_path: Path) -> None:
    template = os.environ.get("VIBEY_VM_E2E_TEMPLATE", "ubuntu-lts")
    subprocess.run(["git", "init", "-q", str(tmp_path / "main")], check=True)  # noqa: S603,S607
    subprocess.run(  # noqa: S603,S607
        ["git", "-C", str(tmp_path / "main"), "worktree", "add", "-q", str(tmp_path / "wt")],
        check=True,
    )
    launcher = VmEngineLauncher(
        LimaRuntime(VmConfig(template), DockerCli()), HostEgressGate(EgressPolicy.parse([]))
    )
    try:
        argv = await launcher.wrap(
            ["echo", "hello"], run_id="e2e", worktree=tmp_path / "wt", env={}
        )
        done = subprocess.run(argv, capture_output=True, text=True, timeout=300, check=False)  # noqa: S603
        assert done.stdout.strip() == "hello"
    finally:
        await launcher.close()
