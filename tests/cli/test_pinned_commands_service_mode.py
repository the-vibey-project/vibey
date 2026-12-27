# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DESIGN's and DECOMPOSE's pinned commands under `[engines] invocation = "service"` (vibey#753):
they go to paidloop over the bus, and no local claudeloop process is started."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.bootstrap.engine.services.service_mode_composition import ServiceModeComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig
from vibey.infrastructure.engine.services.claude_loop_process_factory import (
    ClaudeLoopProcessFactory,
)
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


class AnsweringLoopClient(InMemoryLoopClient):
    """A seat that answers every run: it writes what claudeloop would, or exits `code`."""

    def __init__(self, *, code: int = 0) -> None:
        super().__init__(clock=SystemClock())
        self._code = code

    async def submit_and_wait(
        self,
        request: RunRequest,
        *,
        accept_wait: timedelta,
        run_wait: timedelta,
        on_progress: Callable[..., None] | None = None,
        on_accepted: Callable[..., None] | None = None,
    ) -> RunResult:
        self.submitted.append(request)
        run_id = "20261227-000000-abcdef"
        run_dir = Path(request.cwd) / ".claudeloop" / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        event = {"event_type": "turn.completed", "payload": {"cost_usd": 0.25, "text": "ok"}}
        (run_dir / "events.jsonl").write_text(json.dumps(event) + "\n")
        now = datetime.now(UTC)
        return RunResult(
            run_id=request.run_id,
            status=RunStatus.EXITED,
            exit_code=self._code,
            meta_status=None,
            started_at=now,
            finished_at=now,
            detail="",
            stdout="",
            stderr=f"Run id: {run_id}\n" if self._code == 0 else "seat said no",
            cached_at=None,
        )


def composition(client: InMemoryLoopClient) -> ServiceModeComposition:
    return ServiceModeComposition(
        client=client,
        config=LoopServicesConfig(),
        clock=SystemClock(),
        caller="w1",
        probe_cwd=Path("/unused"),
    )


async def test_the_session_runs_through_paidloop_and_its_spend_is_recorded(
    tmp_path: Path,
) -> None:
    client = AnsweringLoopClient()
    spent: list[tuple[int, float]] = []

    async def record(turns: int, dollars: float) -> None:
        spent.append((turns, dollars))

    process, isolation = composition(client).claude_process(
        {}, cwd=tmp_path, max_turns=3, max_dollars=1.0, spend_recorder=record
    )
    result = await process.run(
        RunSpec(
            run_id=uuid4(),
            worktree_path=tmp_path,
            prompt="design it",
            effort=Effort.LOW,
            isolation=isolation,
        )
    )

    assert isolation is IsolationLevel.WORKTREE
    (request,) = client.submitted
    assert (request.loop_id, request.engine_id) == (Loop.PAIDLOOP, "claudeloop")
    assert request.args[0] == "run"
    assert "--max-turns" in request.args
    assert request.cwd == str(tmp_path)
    assert request.capture_output
    assert request.caller == "w1"
    assert result.run_dir.parent.parent.parent == tmp_path
    assert spent == [(result.turns, result.cost_usd)]


@pytest.mark.parametrize(
    "config",
    [
        {"isolation": {"level": "container", "image": "a:1", "gate_image": "b:1"}},
        {"engine_environment": {}},
    ],
)
def test_a_protection_the_bus_cannot_carry_refuses_the_session(
    tmp_path: Path, config: dict[str, Any]
) -> None:
    client = AnsweringLoopClient()
    with pytest.raises(ValueError, match="cannot honour"):
        composition(client).claude_process(
            config, cwd=tmp_path, max_turns=3, max_dollars=1.0, spend_recorder=None
        )
    assert client.submitted == []


def never_local(environment: object, **kwargs: object) -> Any:
    raise AssertionError("service mode starts no local claudeloop process")


@pytest.mark.parametrize("command", ["work", "worker"])
def test_the_cli_sends_design_to_the_bus_in_service_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("VIBEY_ENGINE_INVOCATION", "service")
    monkeypatch.delenv("VIBEY_BUS_AMQP_URL", raising=False)
    client = AnsweringLoopClient(code=3)
    app = InMemoryApp()

    @asynccontextmanager
    async def open_app() -> Any:
        async with app.open_app() as resources:
            yield replace(resources, loop_client=client)

    async def seed_project() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create("svc", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                project.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.DESIGN,
                    kind="design.research",
                    idempotency_key=Job.idempotency_key(
                        project.project_id, project.cycle, "design.research", "prior-art"
                    ),
                    payload={"topic": "prior-art"},
                )
            )
            return project.project_id

    pid = asyncio.run(seed_project())
    args = (
        ["work", str(pid), "--provider", "claudeloop"]
        if command == "work"
        else ["worker", "--once", "--provider", "claudeloop"]
    )
    result = runner.invoke(
        Main.app,
        args,
        obj=CliComposition(
            open_app=open_app, claude_processes=ClaudeLoopProcessFactory(executor=never_local)
        ),
    )

    assert result.exit_code == 0, result.output
    # `worker` also probes its engines over the bus; only DESIGN runs in the project.
    (request, *_) = [sent for sent in client.submitted if sent.cwd == str(tmp_path)]
    assert (request.loop_id, request.engine_id) == (Loop.PAIDLOOP, "claudeloop")
    assert "--web-search" in request.args
