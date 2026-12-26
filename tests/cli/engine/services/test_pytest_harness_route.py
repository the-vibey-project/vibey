# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every root pytest run takes the machine's test lock (#460, 8.e, ADR-0045 section 10)."""

import asyncio
import importlib
import importlib.metadata
import io
import os
import subprocess
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import SimpleNamespace

import pytest

from vibey.cli.engine.services import pytest_harness_route as pr
from vibey.cli.engine.services import pytest_harness_route_plugin as plugin_module
from vibey.cli.engine.services.interfaces import (
    pytest_harness_route_interface,
    pytest_harness_route_plugin_interface,
)
from vibey.infrastructure.engine.services import machine_lock
from vibey.infrastructure.engine.services import test_harness_settings as settings_module


def _config(tmp_path: Path, *args: str, ini: str = "locked") -> SimpleNamespace:
    return SimpleNamespace(
        invocation_params=SimpleNamespace(args=args, dir=tmp_path), getini=lambda name: ini
    )


class Rig:
    def __init__(self, tmp_path: Path, **environ: str) -> None:
        self.tmp_path = tmp_path
        self.environ: dict[str, str] = dict(environ)
        self.stderr = io.StringIO()
        self.route = pr.PytestHarnessRoute(
            self.environ, settings_loader=self.settings, stderr=self.stderr
        )

    def settings(self, env: Mapping[str, str]) -> settings_module.TestHarnessSettings:
        return settings_module.TestHarnessSettings.from_sources(
            None,
            {
                "VIBEY_HARNESS_STATE_DIR": str(self.tmp_path / "state"),
                "HOME": str(self.tmp_path),
                **env,
            },
        )


def test_inside_a_run_passes_through(tmp_path: Path) -> None:
    rig = Rig(tmp_path, VIBEY_HARNESS_RUN="x")
    assert rig.route.pytest_cmdline_main(_config(tmp_path, ini="queue")) is None  # type: ignore[arg-type]


@pytest.mark.parametrize("flag", sorted(pr.PytestHarnessRoute.PASS_THROUGH))
def test_pass_through_flags(tmp_path: Path, flag: str) -> None:
    rig = Rig(tmp_path)
    assert rig.route.pytest_cmdline_main(_config(tmp_path, flag)) is None  # type: ignore[arg-type]
    assert not (tmp_path / "state").exists()


def test_off_passes_through(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert rig.route.pytest_cmdline_main(_config(tmp_path, ini="off")) is None  # type: ignore[arg-type]
    assert rig.stderr.getvalue() == ""
    assert not (tmp_path / "state").exists()


def test_env_beats_the_ini(tmp_path: Path) -> None:
    rig = Rig(tmp_path, VIBEY_HARNESS_ROUTE=" QUEUE ")
    assert rig.route.mode(_config(tmp_path, ini="off")).value == "queue"  # type: ignore[arg-type]
    rig.environ["VIBEY_HARNESS_ROUTE"] = "  "
    assert rig.route.mode(_config(tmp_path, ini="locked")).value == "locked"  # type: ignore[arg-type]


def test_forced_off_names_the_bypass(tmp_path: Path) -> None:
    rig = Rig(tmp_path, VIBEY_HARNESS_ROUTE="off")
    assert rig.route.pytest_cmdline_main(_config(tmp_path)) is None  # type: ignore[arg-type]
    assert rig.stderr.getvalue() == (
        "vibey test-harness: routing bypassed by VIBEY_HARNESS_ROUTE=off\n"
    )


def test_an_invalid_mode_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(pytest.UsageError, match="must be one of"):
        Rig(tmp_path).route.pytest_cmdline_main(_config(tmp_path, ini="maybe"))  # type: ignore[arg-type]


def test_a_bad_harness_variable_is_a_usage_error(tmp_path: Path) -> None:
    rig = Rig(tmp_path, VIBEY_HARNESS_WAIT_SECONDS="soon")
    with pytest.raises(pytest.UsageError, match="VIBEY_HARNESS_WAIT_SECONDS"):
        rig.route.pytest_cmdline_main(_config(tmp_path))  # type: ignore[arg-type]


def test_queue_is_refused_in_this_build(tmp_path: Path) -> None:
    with pytest.raises(pytest.UsageError, match="queue is not available"):
        Rig(tmp_path).route.pytest_cmdline_main(_config(tmp_path, ini="queue"))  # type: ignore[arg-type]


async def _free(path: Path) -> bool:
    hold = await machine_lock.MachineLock(path, poll_seconds=0.01).acquire(
        timeout_seconds=0.05, holder={}
    )
    if hold is None:
        return False
    hold.release()
    return True


def test_locked_holds_the_lock_and_marks_the_process(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert rig.route.pytest_cmdline_main(_config(tmp_path, "-q")) is None  # type: ignore[arg-type]
    assert rig.environ["VIBEY_HARNESS_RUN"] == f"locked-{os.getpid()}"
    assert "locked (one test run at a time on this machine)" in rig.stderr.getvalue()
    assert asyncio.run(_free(rig.settings({}).lock_path)) is False


@pytest.fixture
def held(tmp_path: Path) -> Iterator[Path]:
    path = Rig(tmp_path).settings({}).lock_path
    lock = machine_lock.MachineLock(path, poll_seconds=0.01)
    hold = asyncio.run(lock.acquire(timeout_seconds=1, holder={}))
    assert hold is not None
    yield path
    hold.release()


def test_locked_times_out_with_75_and_names_the_holder(tmp_path: Path, held: Path) -> None:
    rig = Rig(tmp_path, VIBEY_HARNESS_WAIT_SECONDS="1")
    assert rig.route.pytest_cmdline_main(_config(tmp_path)) == 75  # type: ignore[arg-type]
    assert f"held by pid {os.getpid()} since " in rig.stderr.getvalue()
    assert "waited 1s" in rig.stderr.getvalue()


def test_a_holder_that_left_no_file_is_unknown(tmp_path: Path, held: Path) -> None:
    held.with_name(held.name + ".holder.json").unlink()
    rig = Rig(tmp_path, VIBEY_HARNESS_WAIT_SECONDS="1")
    assert rig.route.pytest_cmdline_main(_config(tmp_path)) == 75  # type: ignore[arg-type]
    assert "held by an unknown process" in rig.stderr.getvalue()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory modes")
def test_locked_without_a_writable_state_dir_runs_directly(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed"
    sealed.mkdir(mode=0o500)
    rig = Rig(tmp_path, VIBEY_HARNESS_STATE_DIR=str(sealed / "state"))
    try:
        assert rig.route.pytest_cmdline_main(_config(tmp_path)) is None  # type: ignore[arg-type]
    finally:
        sealed.chmod(0o700)
    assert rig.environ["VIBEY_HARNESS_RUN"] == f"direct-{os.getpid()}"
    assert "running directly (not serialised, not recorded)" in rig.stderr.getvalue()


def test_the_entry_point_is_registered() -> None:
    found = {entry.name: entry.value for entry in importlib.metadata.entry_points(group="pytest11")}
    assert found["vibey_harness_route"] == (
        "vibey.cli.engine.services.pytest_harness_route_plugin:PytestHarnessRoutePlugin"
    )


class Parser:
    def __init__(self) -> None:
        self.ini: dict[str, str] = {}

    def addini(self, name: str, help: str, default: str) -> None:
        self.ini[name] = default


def test_the_plugin_declares_the_ini_key_and_delegates(tmp_path: Path) -> None:
    # pytest loads the plugin before coverage starts; a reload executes it under measurement.
    module = importlib.reload(plugin_module)
    parser = Parser()
    module.PytestHarnessRoutePlugin.pytest_addoption(parser)  # type: ignore[arg-type]
    assert parser.ini == {pr.PytestHarnessRoute.INI_NAME: "off"}
    # A run already inside a run passes through, so no lock is touched here.
    config = _config(tmp_path, "--help")
    assert module.PytestHarnessRoutePlugin.pytest_cmdline_main(config) is None  # type: ignore[arg-type]
    assert module.PytestHarnessRoutePlugin.pytest_cmdline_main(config) is None  # type: ignore[arg-type]
    importlib.reload(pytest_harness_route_plugin_interface)


def _child(tmp_path: Path, **extra: str) -> subprocess.CompletedProcess[str]:
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    (project / "pytest.ini").write_text("[pytest]\nvibey_harness_route = locked\n")
    (project / "test_x.py").write_text(
        "import os\n\ndef test_marked():\n"
        "    assert os.environ['VIBEY_HARNESS_RUN'].startswith('locked-')\n"
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("VIBEY_HARNESS_RUN", "VIBEY_HARNESS_ROUTE")
        and not k.startswith(("COV_", "PYTEST_"))
    }
    env |= {"VIBEY_HARNESS_STATE_DIR": str(tmp_path / "state"), **extra}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_end_to_end_locked_run(tmp_path: Path) -> None:
    done = _child(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "vibey test-harness: locked" in done.stderr


def test_end_to_end_waits_for_a_held_lock(tmp_path: Path, held: Path) -> None:
    done = _child(tmp_path, VIBEY_HARNESS_WAIT_SECONDS="1")
    assert done.returncode == 75, done.stdout + done.stderr
    assert "held by pid" in done.stderr


def test_classes_satisfy_their_interfaces(tmp_path: Path) -> None:
    assert isinstance(
        Rig(tmp_path).route, pytest_harness_route_interface.PytestHarnessRouteInterface
    )
    assert isinstance(
        plugin_module.PytestHarnessRoutePlugin,
        pytest_harness_route_plugin_interface.PytestHarnessRoutePluginInterface,
    )
