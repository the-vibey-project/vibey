# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One test run, bounded, logged and killed as a group (#453, 8.e, ADR-0045 section 4)."""

import asyncio
import json
import os
import shutil
import signal
import stat
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes import harness_executor as fake
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.domain.engine.services.test_harness_config import TestHarnessConfig as _Keys
from vibey.infrastructure.engine.services import harness_child_environment as hce
from vibey.infrastructure.engine.services import machine_load_reader as mlr
from vibey.infrastructure.engine.services import test_harness_run_executor as ex
from vibey.infrastructure.engine.services.interfaces import (
    harness_child_environment_interface,
    machine_load_reader_interface,
    test_harness_run_executor_interface,
)
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper

REPO = Path(__file__).resolve().parents[4]


def _executor(**kwargs: object) -> ex.TestHarnessRunExecutor:
    return ex.TestHarnessRunExecutor(
        reaper=ProcessReaper(grace_seconds=2.0),
        load=fake.FixedMachineLoadReader(),
        **kwargs,  # type: ignore[arg-type]
    )


def _env(tmp_path: Path, request: tuple[tuple[str, str], ...] = ()) -> dict[str, str]:
    environ = {
        name: value
        for name, value in os.environ.items()
        if name not in ("VIBEY_HARNESS_RUN", "VIBEY_HARNESS_ROUTE")
    }
    return hce.HarnessChildEnvironment(EnvNamePatterns(_Keys().base_env)).build(
        instance_environ=environ,
        request_env=request,
        run_id=uuid4(),
        coverage_file=tmp_path / "data" / ".coverage",
    )


async def _run(
    executor: ex.TestHarnessRunExecutor,
    tmp_path: Path,
    code: str,
    *,
    bound: float = 30,
    pass_fds: tuple[int, ...] = (),
) -> object:
    return await executor.run(
        argv=(sys.executable, "-c", code),
        cwd=tmp_path,
        env=_env(tmp_path),
        bound_seconds=bound,
        log_path=tmp_path / "run.log",
        pass_fds=pass_fds,
    )


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


async def _gone(pid: int) -> bool:
    for _ in range(100):
        if not _alive(pid):
            return True
        await asyncio.sleep(0.02)
    return False


async def _written(path: Path) -> str:
    for _ in range(250):
        if path.exists() and path.read_text():
            return path.read_text()
        await asyncio.sleep(0.02)
    raise AssertionError(f"{path} never appeared")


SPAWNS_A_GRANDCHILD = (
    "import subprocess, sys, time, pathlib\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
    "pathlib.Path('pid').write_text(str(child.pid))\n"
    "time.sleep(30)\n"
)


async def test_exit_code_and_log(tmp_path: Path) -> None:
    out = await _executor().run(
        argv=(sys.executable, "-c", "import sys; print('hello'); sys.exit(3)"),
        cwd=tmp_path,
        env=_env(tmp_path),
        bound_seconds=30,
        log_path=tmp_path / "run.log",
    )
    assert (out.exit_code, out.timed_out, out.unexecutable) == (3, False, False)
    assert out.output_tail == "hello\n"
    assert (tmp_path / "run.log").read_text() == "hello\n"
    assert stat.S_IMODE((tmp_path / "run.log").stat().st_mode) == 0o600
    assert out.duration_seconds > 0
    assert out.load_before == out.load_after == fake.FixedMachineLoadReader().read()


async def test_signal_exit_is_negative(tmp_path: Path) -> None:
    out = await _run(
        _executor(), tmp_path, "import os, signal; os.kill(os.getpid(), signal.SIGTERM)"
    )
    assert out.exit_code == -signal.SIGTERM  # type: ignore[attr-defined]


async def test_output_tail_is_capped(tmp_path: Path) -> None:
    out = await _run(_executor(tail_bytes=4), tmp_path, "print('abcdefgh', end='')")
    assert out.output_tail == "efgh"  # type: ignore[attr-defined]


def test_tail_of_a_missing_log_is_empty(tmp_path: Path) -> None:
    assert _executor().tail(tmp_path / "none.log") == ""


async def test_bound_kills_the_group(tmp_path: Path) -> None:
    out = await _run(_executor(), tmp_path, SPAWNS_A_GRANDCHILD, bound=2)
    assert out.timed_out is True  # type: ignore[attr-defined]
    assert out.detail == "exceeded the run bound of 2s"  # type: ignore[attr-defined]
    assert await _gone(int((tmp_path / "pid").read_text()))


async def test_stop_kills_the_run_in_flight(tmp_path: Path) -> None:
    executor = _executor()
    running = asyncio.create_task(_run(executor, tmp_path, SPAWNS_A_GRANDCHILD))
    pid = int(await _written(tmp_path / "pid"))
    assert await executor.stop() is True
    out = await running
    assert out.exit_code == -signal.SIGKILL  # type: ignore[attr-defined]
    assert await _gone(pid)


async def test_a_cancelled_run_leaves_no_process(tmp_path: Path) -> None:
    running = asyncio.create_task(_run(_executor(), tmp_path, SPAWNS_A_GRANDCHILD))
    pid = int(await _written(tmp_path / "pid"))
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    assert await _gone(pid)


async def test_stop_with_nothing_running_is_false() -> None:
    assert await _executor().stop() is False


async def test_missing_binary_is_unexecutable(tmp_path: Path) -> None:
    out = await _executor().run(
        argv=(str(tmp_path / "no-such-binary"),),
        cwd=tmp_path,
        env={},
        bound_seconds=5,
        log_path=tmp_path / "run.log",
    )
    assert (out.unexecutable, out.exit_code, out.timed_out) == (True, None, False)
    assert out.detail.startswith(f"cannot execute {tmp_path / 'no-such-binary'}: ")


async def test_pass_fds_reach_the_child(tmp_path: Path) -> None:
    read, write = os.pipe()
    try:
        await _run(_executor(), tmp_path, f"import os; os.write({write}, b'x')", pass_fds=(write,))
        assert os.read(read, 1) == b"x"
    finally:
        os.close(read)
        os.close(write)


def test_child_environment_is_exact(tmp_path: Path) -> None:
    run_id = uuid4()
    built = hce.HarnessChildEnvironment(EnvNamePatterns(("PATH", "LC_*", "GIT_*"))).build(
        instance_environ={
            "PATH": "/bin",
            "LC_ALL": "C",
            "SECRET": "s",
            "GIT_DIR": "/elsewhere",
        },
        request_env=(("GIT_WORK_TREE", "/w"), ("VIBEY_TEST_X", "1")),
        run_id=run_id,
        coverage_file=tmp_path / ".coverage",
    )
    assert built == {
        "PATH": "/bin",
        "LC_ALL": "C",
        "VIBEY_TEST_X": "1",
        "VIBEY_HARNESS_RUN": str(run_id),
        "COVERAGE_FILE": str(tmp_path / ".coverage"),
    }


async def test_the_child_sees_no_git_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_DIR", "/elsewhere")
    monkeypatch.setenv("VIBEY_NOT_PASSED", "1")
    out = await _run(
        _executor(), tmp_path, "import json, os; print(json.dumps(sorted(os.environ)))"
    )
    names = json.loads(out.output_tail)  # type: ignore[attr-defined]
    assert "VIBEY_HARNESS_RUN" in names
    assert not [n for n in names if n.startswith("GIT_") or n == "VIBEY_NOT_PASSED"]


async def test_coverage_file_is_private_under_xdist(tmp_path: Path) -> None:
    project = tmp_path / "project"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_text("")
    (project / "pkg" / "mod.py").write_text("def one() -> int:\n    return 1\n")
    (project / "test_mod.py").write_text(
        "from pkg import mod\n\ndef test_a(): assert mod.one()\n\ndef test_b(): assert mod.one()\n"
    )
    (project / "pyproject.toml").write_text("[tool.coverage.run]\nparallel = true\n")
    (tmp_path / "data").mkdir()
    out = await _executor().run(
        argv=(sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-n", "2", "--cov=pkg"),
        cwd=project,
        env=_env(tmp_path),
        bound_seconds=120,
        log_path=tmp_path / "run.log",
    )
    assert out.exit_code == 0, out.output_tail
    assert (tmp_path / "data" / ".coverage").exists()
    assert not list(project.glob(".coverage*"))


@pytest.mark.skipif(
    shutil.which("uv") is None or not (REPO / ".venv").is_dir(),
    reason="needs uv and the repository's .venv",
)
async def test_uv_run_no_sync_uses_the_repository_venv(tmp_path: Path) -> None:
    out = await _executor().run(
        argv=("uv", "run", "--no-sync", "python", "-c", "import sys; print(sys.prefix)"),
        cwd=REPO / "src" / "vibey" / "cli" / "qwenloop",
        env=_env(tmp_path),
        bound_seconds=60,
        log_path=tmp_path / "run.log",
    )
    assert out.exit_code == 0, out.output_tail
    assert str(REPO / ".venv") in out.output_tail


def test_load_reader_reads_and_handles_oserror() -> None:
    load = mlr.MachineLoadReader().read()
    assert load is not None
    assert load.cpu_count == os.cpu_count()

    def unreadable() -> tuple[float, float, float]:
        raise OSError("no load average")

    assert mlr.MachineLoadReader(loadavg=unreadable).read() is None


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(
        _executor(), test_harness_run_executor_interface.TestHarnessRunExecutorInterface
    )
    assert isinstance(
        hce.HarnessChildEnvironment(EnvNamePatterns(())),
        harness_child_environment_interface.HarnessChildEnvironmentInterface,
    )
    for reader in (mlr.MachineLoadReader(), fake.FixedMachineLoadReader()):
        assert isinstance(reader, machine_load_reader_interface.MachineLoadReaderInterface)
