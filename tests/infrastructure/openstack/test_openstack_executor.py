# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `openstack` executor: its own allow-listed environment, proved with a real stand-in
process. The worker's secrets, `VIBEY_PG_URL` above all, never reach the CLI."""

import asyncio
import os
import stat
from pathlib import Path

import pytest

from vibey.infrastructure.engine.services.interfaces.open_stack_cli_subprocess_executor_interface import (
    OpenStackCliSubprocessExecutorInterface,
)
from vibey.infrastructure.engine.services.open_stack_cli_subprocess_executor import (
    OpenStackCliSubprocessExecutor,
)


def _script(tmp_path: Path, body: str) -> str:
    path = tmp_path / "openstack"
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


async def test_the_cli_sees_its_credentials_and_none_of_the_workers_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in {
        "OS_CLOUD": "cloud-1",
        "OS_APPLICATION_CREDENTIAL_SECRET": "keystone",
        "OS_PASSWORD": "keystone",
        "VIBEY_PG_URL": "postgresql://vibey:secret@db/vibey",
        "PGPASSWORD": "secret",
        "GH_TOKEN": "secret",
    }.items():
        monkeypatch.setenv(name, value)
    executor = OpenStackCliSubprocessExecutor()

    result = await executor.execute((_script(tmp_path, 'env | sed "s/=.*//"; echo no >&2'),))

    names = set(result.stdout.split())
    assert {"PATH", "OS_CLOUD", "OS_APPLICATION_CREDENTIAL_SECRET"} <= names
    assert not names & {"VIBEY_PG_URL", "PGPASSWORD", "OS_PASSWORD", "GH_TOKEN"}
    assert (result.returncode, result.stderr) == (0, "no\n")
    assert isinstance(executor, OpenStackCliSubprocessExecutorInterface)


def test_an_operator_can_declare_more_but_never_vibeys_own() -> None:
    executor = OpenStackCliSubprocessExecutor(env_allow=("REQUESTS_CA_BUNDLE",))

    assert executor.environment.allow_list.admits("REQUESTS_CA_BUNDLE")
    with pytest.raises(ValueError, match="VIBEY_PG_URL"):
        OpenStackCliSubprocessExecutor(env_allow=("VIBEY_PG_URL",))


@pytest.mark.parametrize("argv", [("git", "status"), ()])
async def test_the_executor_runs_openstack_only(argv: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="openstack only"):
        await OpenStackCliSubprocessExecutor().execute(argv)


async def test_a_cancelled_call_terminates_and_reaps_its_process(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    # More than the pipe and the stream buffer hold, so the pid is written only once
    # `execute` is reading. A cancel before that is asyncio's to clean up, not ours.
    body = f'head -c 1048576 /dev/zero; echo $$ > "{pid_file}"; exec sleep 30'
    command = _script(tmp_path, body)
    task = asyncio.create_task(OpenStackCliSubprocessExecutor().execute((command,)))
    async with asyncio.timeout(10):
        while not (pid_file.exists() and pid_file.read_text().strip()):
            await asyncio.sleep(0.01)

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)


async def test_a_clouds_yaml_in_the_workers_directory_is_never_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The CLI searches its working directory for clouds.yaml before the operator's own, so a
    file written into a project could point the login somewhere else."""
    command = _script(tmp_path, "pwd; ls -A")
    (tmp_path / "clouds.yaml").write_text("clouds: {}")
    monkeypatch.chdir(tmp_path)

    result = await OpenStackCliSubprocessExecutor().execute((command,))

    [directory] = result.stdout.splitlines()  # an empty directory: nothing but `pwd`
    assert Path(directory).resolve() != tmp_path.resolve()
    assert not Path(directory).exists()
