# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Coverage gates run inside the run, and the data is kept for reuse (#454, 8.e, ADR-0045
section 8)."""

import asyncio
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.infrastructure.engine.services import coverage_data_keeper as cdk
from vibey.infrastructure.engine.services import coverage_gates as cg
from vibey.infrastructure.engine.services.interfaces import (
    coverage_data_keeper_interface,
    coverage_gates_interface,
)

COVERAGE = (sys.executable, "-m", "coverage")
ENV = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}


def _data(tmp_path: Path) -> Path:
    (tmp_path / "mod.py").write_text(
        "def used() -> int:\n    return 1\n\n\ndef unused() -> int:\n    return 2\n\n\nused()\n"
    )
    data = tmp_path / "data"
    subprocess.run(
        [*COVERAGE, "run", f"--data-file={data}", "mod.py"], cwd=tmp_path, env=ENV, check=True
    )
    return data


async def test_gate_passes_and_fails_on_real_data(tmp_path: Path) -> None:
    data = _data(tmp_path)
    reports = await cg.CoverageGates(coverage_command=COVERAGE).check(
        cwd=tmp_path,
        data_file=data,
        gates=(CoverageGate("*mod.py", 100), CoverageGate("*mod.py", 0)),
        env=ENV,
    )
    assert [(r.passed, r.exit_code, r.fail_under) for r in reports] == [
        (False, 2, 100),
        (True, 0, 0),
    ]
    assert "mod.py" in reports[0].output


async def test_missing_data_fails_every_gate_without_spawning(tmp_path: Path) -> None:
    gates = cg.CoverageGates(coverage_command=(str(tmp_path / "no-such-binary"),))
    data = tmp_path / "none"
    reports = await gates.check(
        cwd=tmp_path,
        data_file=data,
        gates=(CoverageGate("a", 100), CoverageGate("b", 0)),
        env={},
    )
    assert [(r.include, r.passed, r.exit_code, r.output) for r in reports] == [
        ("a", False, -1, f"no coverage data at {data}"),
        ("b", False, -1, f"no coverage data at {data}"),
    ]


async def test_gate_output_is_capped(tmp_path: Path) -> None:
    (tmp_path / "data").write_text("")
    gates = cg.CoverageGates(
        coverage_command=(sys.executable, "-c", "print('x' * 100, end='')"), output_cap=5
    )
    (report,) = await gates.check(
        cwd=tmp_path, data_file=tmp_path / "data", gates=(CoverageGate("a", 1),), env=ENV
    )
    assert report.output == "xxxxx"


async def test_gate_timeout_fails(tmp_path: Path) -> None:
    (tmp_path / "data").write_text("")
    gates = cg.CoverageGates(
        coverage_command=(sys.executable, "-c", "import time; time.sleep(5)"),
        timeout_seconds=0.3,
    )
    (report,) = await gates.check(
        cwd=tmp_path, data_file=tmp_path / "data", gates=(CoverageGate("a", 1),), env=ENV
    )
    assert (report.passed, report.exit_code) == (False, -1)
    assert report.output == "coverage report exceeded 0.3s"


async def test_a_cancelled_gate_leaves_no_process(tmp_path: Path) -> None:
    (tmp_path / "data").write_text("")
    gates = cg.CoverageGates(
        coverage_command=(
            sys.executable,
            "-c",
            "import os, pathlib, time; pathlib.Path('pid').write_text(str(os.getpid())); "
            "time.sleep(30)",
        )
    )
    running = asyncio.create_task(
        gates.check(
            cwd=tmp_path, data_file=tmp_path / "data", gates=(CoverageGate("a", 1),), env=ENV
        )
    )
    for _ in range(250):
        if (tmp_path / "pid").exists() and (tmp_path / "pid").read_text():
            break
        await asyncio.sleep(0.02)
    pid = int((tmp_path / "pid").read_text())
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_keeper_round_trip(tmp_path: Path) -> None:
    keeper = cdk.CoverageDataKeeper()
    data = tmp_path / "data"
    data.write_bytes(b"lines")
    kept = keeper.keep(data_file=data, keep_dir=tmp_path)
    assert kept == tmp_path / "coverage"
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    work = tmp_path / "work"
    work.mkdir()
    (work / ".coverage").write_bytes(b"older")
    assert keeper.restore(kept=kept, cwd=work) is True
    assert (work / ".coverage").read_bytes() == b"lines"
    assert [p.name for p in work.iterdir()] == [".coverage"]


def test_restore_of_nothing_is_false(tmp_path: Path) -> None:
    keeper = cdk.CoverageDataKeeper()
    assert keeper.keep(data_file=tmp_path / "none", keep_dir=tmp_path) is None
    assert keeper.restore(kept=None, cwd=tmp_path) is False
    assert keeper.restore(kept=tmp_path / "gone", cwd=tmp_path) is False
    assert not (tmp_path / ".coverage").exists()


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(
        cg.CoverageGates(coverage_command=COVERAGE),
        coverage_gates_interface.CoverageGatesInterface,
    )
    assert isinstance(
        cdk.CoverageDataKeeper(), coverage_data_keeper_interface.CoverageDataKeeperInterface
    )
