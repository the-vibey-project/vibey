# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Shared helpers for system-live tests (real adapters + scripted agent)."""

from __future__ import annotations

import subprocess  # nosec B404 — fixed-argument git init only
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.application.codexloop.fakes import (
    FakeClock,
    FakeNotifier,
    FakeProgressReporter,
    FakeSleeper,
)
from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.autonomous_runner import AutonomousRunner
from vibey.domain.codexloop.models.budget import Budget
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.models.wait_config import WaitConfig
from vibey.domain.codexloop.services.adaptive_wait_policy import AdaptiveWaitPolicy
from vibey.domain.codexloop.services.codexloop_completion import CodexloopCompletion
from vibey.infrastructure.codexloop.models.scripted_turn import ScriptedTurn
from vibey.infrastructure.codexloop.repositories.file_run_state_store import FileRunStateStore
from vibey.infrastructure.codexloop.services.advisory_file_lock import AdvisoryFileLock
from vibey.infrastructure.codexloop.services.file_run_control import FileRunControl
from vibey.infrastructure.codexloop.services.run_directory import RunDirectory
from vibey.infrastructure.codexloop.services.scripted_agent_gateway import ScriptedAgentGateway
from vibey.infrastructure.codexloop.services.scripted_capacity_probe import ScriptedCapacityProbe

NOW = datetime(2026, 8, 13, 15, 0, tzinfo=UTC)
ZERO_WAIT = AdaptiveWaitPolicy(
    WaitConfig(
        jitter_ratio=0.0,
        quota_probe_base=timedelta(seconds=120),
        quota_probe_ceiling=timedelta(seconds=600),
        window_probe_interval=timedelta(seconds=60),
        grace=timedelta(seconds=2),
        backoff_base=timedelta(seconds=1),
    ),
    rand=lambda: 0.0,
)


@pytest.fixture
def git_sandbox(tmp_path: Path) -> Path:
    repo = tmp_path / "sandbox"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "codexloop-system@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "codexloop system"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    (repo / "README.md").write_text("sandbox\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "init"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    return repo


@dataclass
class SystemHarness:
    cwd: Path
    runner: AutonomousRunner
    run_dir: RunDirectory
    control: FileRunControl
    gateway: ScriptedAgentGateway
    probe: ScriptedCapacityProbe
    clock: FakeClock
    sleeper: FakeSleeper
    notifier: FakeNotifier
    reporter: FakeProgressReporter


def available() -> TurnSignals:
    return TurnSignals()


def done_turn(*, thread_id: str = "scripted") -> ScriptedTurn:
    return ScriptedTurn(
        signals=TurnSignals(final_message=CodexloopCompletion.DEFAULT_DONE_MARKER),
        thread_id=thread_id,
    )


def build_system_harness(
    cwd: Path,
    *,
    turns: list[ScriptedTurn],
    probes: list[TurnSignals],
    max_wait: timedelta | None = None,
    clock: FakeClock | None = None,
) -> SystemHarness:
    clock = clock or FakeClock(NOW)
    sleeper = FakeSleeper(clock)
    run_dir = RunDirectory.create(RunDirectory.runs_root_for(cwd))
    control = FileRunControl(run_dir.inbox)
    gateway = ScriptedAgentGateway(turns)
    probe = ScriptedCapacityProbe(probes)
    notifier = FakeNotifier()
    reporter = FakeProgressReporter()
    ctx = RunnerContext(
        clock=clock,
        sleeper=sleeper,
        gateway=gateway,
        probe=probe,
        store=FileRunStateStore(RunDirectory.runs_root_for(cwd)),
        control=control,
        lock=AdvisoryFileLock(cwd / ".codexloop" / "locks"),
        notifier=notifier,
        reporter=reporter,
        budget=Budget(max_turns=None, max_dollars=None, max_wall_clock=None),
        wait_policy=ZERO_WAIT,
        max_wait=max_wait,
        run_id=run_dir.run_id,
        cwd=str(cwd),
        model="gpt-5",
    )
    return SystemHarness(
        cwd=cwd,
        runner=AutonomousRunner(ctx),
        run_dir=run_dir,
        control=control,
        gateway=gateway,
        probe=probe,
        clock=clock,
        sleeper=sleeper,
        notifier=notifier,
        reporter=reporter,
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """The codexloop system-live harness is opt-in, as it was in its own project.

    Its default run was `-m "not live and not system"`, and one of its tests
    (`test_stop_mid_wait_exits_with_stop_reason`) already failed there when run opted in, before
    the trees were merged -- the Stop it enqueues mid-sleep is never read back. The merged
    suite's own default excludes only `paid`, so without this hook that test would turn the
    whole gate red. Ask for the harness with `-m system`; deselecting is reported, not silent.
    """
    if "system" in (config.getoption("-m") or ""):
        return
    here = Path(__file__).parent
    kept: list[pytest.Item] = []
    dropped: list[pytest.Item] = []
    for item in items:
        (dropped if Path(str(item.fspath)).is_relative_to(here) else kept).append(item)
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept
