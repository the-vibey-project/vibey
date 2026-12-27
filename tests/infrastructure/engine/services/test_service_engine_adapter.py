# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`ServiceEngineAdapter` (#587): a run submitted to a loop and followed on the shared volume."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.infrastructure.engine.models.process_error import ProcessError
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.interfaces.service_engine_adapter_interface import (
    ServiceEngineAdapterInterface,
)
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate
from vibey.infrastructure.engine.services.service_engine_adapter import ServiceEngineAdapter

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
DESCRIPTOR = ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP]


class Clock:
    def now(self) -> datetime:
        return NOW


def spec(worktree: Path, **changes: Any) -> RunSpec:
    return replace(
        RunSpec(
            run_id=uuid4(),
            worktree_path=worktree,
            prompt="Do the work",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        ),
        **changes,
    )


def accepted(run: RunSpec) -> RunAccepted:
    return RunAccepted(
        run_id=run.run_id,
        loop_id=Loop.PAIDLOOP,
        engine_id="claudeloop",
        seat="claudeloop",
        model=None,
        instance="one",
        pid=4321,
        started_at=NOW,
        queued_seconds=0.0,
    )


def result(run: RunSpec, **changes: Any) -> RunResult:
    return replace(
        RunResult(
            run_id=run.run_id,
            status=RunStatus.EXITED,
            exit_code=75,
            meta_status=None,
            started_at=NOW,
            finished_at=NOW,
            detail="",
            stdout=None,
            stderr=None,
            cached_at=None,
        ),
        **changes,
    )


class Held(InMemoryLoopClient):
    """Accepts, then answers only once released."""

    def __init__(self, run: RunSpec, answer: RunResult | Exception) -> None:
        super().__init__(clock=Clock())
        self.answer = answer
        self.acceptance = accepted(run)
        self.release = asyncio.Event()

    async def submit_and_wait(self, request: Any, **waits: Any) -> RunResult:
        self.submitted.append(request)
        on_accepted: Callable[[RunAccepted], None] = waits["on_accepted"]
        on_accepted(self.acceptance)
        on_accepted(self.acceptance)  # a redelivered acceptance changes nothing
        await self.release.wait()
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def adapter(client: InMemoryLoopClient, **changes: Any) -> ServiceEngineAdapter:
    settings: dict[str, Any] = {
        "descriptor": DESCRIPTOR,
        "engine_id": EngineId.CLAUDELOOP,
        "model": None,
        "route_id": None,
        "loop_id": Loop.PAIDLOOP,
        "client": client,
        "config": LoopConfig(supersede_grace_seconds=1),
        "clock": Clock(),
        "caller": "w1",
        "events_wait_seconds": 0.05,
    }
    return ServiceEngineAdapter(**{**settings, **changes})


def write_run(handle: RunHandle, *, meta: str | None) -> None:
    handle.run_dir.mkdir(parents=True, exist_ok=True)
    event = {"event_type": "run.started", "at": NOW.isoformat(), "payload": {}}
    (handle.run_dir / "events.jsonl").write_text(json.dumps(event) + "\n")
    if meta is not None:
        (handle.run_dir / "meta.json").write_text(json.dumps({"status": meta}))


async def test_start_submits_the_run_and_returns_the_accepted_handle(tmp_path: Path) -> None:
    run = spec(tmp_path)
    client = Held(run, result(run))
    model = uuid4()

    service = adapter(client, route_id=model, model="m1")
    handle = await service.start(run)

    (request,) = client.submitted
    assert request.args == RunArgvTemplate.build_argv(DESCRIPTOR, run)[1:]
    assert (request.cwd, request.run_dir) == (str(tmp_path), f".claudeloop/runs/{run.run_id}")
    assert (request.route_id, request.model_pin, request.supersedes) == (model, "m1", None)
    assert handle == RunHandle(
        run_id=run.run_id,
        engine_id=EngineId.CLAUDELOOP,
        run_dir=tmp_path / request.run_dir,
        pid=4321,
    )
    assert "Do the work" in (tmp_path / ".vibey" / "plans" / f"{run.run_id}.md").read_text()
    assert service.run_exit_code(handle) is None
    client.release.set()
    assert isinstance(service, ServiceEngineAdapterInterface)


async def test_a_supersede_key_and_a_resumed_session(tmp_path: Path) -> None:
    run = spec(tmp_path, supersede_key="job-1", attempt=2, session_id="s1")
    client = Held(run, result(run))

    await adapter(client).start(run)

    (request,) = client.submitted
    assert request.supersedes == RunSupersede(key="job-1", attempt=2)
    assert request.args[:2] == ("resume", "s1")
    assert not (tmp_path / ".vibey").exists()
    client.release.set()


async def test_tail_reads_the_run_directory_and_waits_for_the_exit_code(tmp_path: Path) -> None:
    run = spec(tmp_path)
    client = Held(run, result(run))
    service = adapter(client)
    handle = await service.start(run)
    write_run(handle, meta="finished")
    asyncio.get_running_loop().call_later(0.05, client.release.set)

    events = [event async for event in service.tail(handle)]

    assert len(events) == 1
    assert service.run_exit_code(handle) == 75
    service.release_diagnostics(handle)
    assert service.run_exit_code(handle) is None
    assert [event async for event in service.tail(handle)] == events


async def test_tail_ends_when_the_result_arrives_without_a_terminal_status(
    tmp_path: Path,
) -> None:
    run = spec(tmp_path)
    client = Held(run, result(run, exit_code=None, status=RunStatus.ABANDONED))
    service = adapter(client)
    handle = await service.start(run)
    write_run(handle, meta=None)
    client.release.set()

    async with asyncio.timeout(10):
        assert len([event async for event in service.tail(handle)]) == 1
    assert service.run_exit_code(handle) == ServiceEngineAdapter.NO_EXIT_CODE


async def test_a_lost_client_still_ends_the_run(tmp_path: Path) -> None:
    run = spec(tmp_path)
    client = Held(run, RuntimeError("bus gone"))
    service = adapter(client)
    handle = await service.start(run)
    client.release.set()
    await asyncio.sleep(0.01)

    assert service.run_exit_code(handle) == ServiceEngineAdapter.NO_EXIT_CODE


async def test_no_seat_in_time_is_saturation(tmp_path: Path) -> None:
    with pytest.raises(EngineQueueSaturated):
        await adapter(InMemoryLoopClient(clock=Clock())).start(spec(tmp_path))


async def test_a_refused_run_is_a_failed_start(tmp_path: Path) -> None:
    run = spec(tmp_path)
    refusal = result(run, status=RunStatus.UNROUTABLE, exit_code=None, detail="no seat for it")
    client = InMemoryLoopClient(clock=Clock(), results={run.run_id: refusal})

    with pytest.raises(ProcessError, match="unroutable: no seat for it"):
        await adapter(client).start(run)


async def test_a_replayed_finished_run_needs_no_acceptance(tmp_path: Path) -> None:
    run = spec(tmp_path)
    client = InMemoryLoopClient(clock=Clock(), results={run.run_id: result(run, cached_at=NOW)})
    service = adapter(client)

    handle = await service.start(run)

    assert handle.pid is None
    assert service.run_exit_code(handle) == 75


async def test_a_cancelled_start_cancels_the_submission(tmp_path: Path) -> None:
    class Silent(InMemoryLoopClient):
        cancelled = False

        async def submit_and_wait(self, request: Any, **waits: Any) -> RunResult:
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                Silent.cancelled = True
                raise
            raise AssertionError("unreachable")

    starting = asyncio.create_task(adapter(Silent(clock=Clock())).start(spec(tmp_path)))
    await asyncio.sleep(0.01)
    starting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await starting
    await asyncio.sleep(0.01)

    assert Silent.cancelled


async def test_another_isolation_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="refusing to run it"):
        await adapter(InMemoryLoopClient(clock=Clock())).start(
            spec(tmp_path, isolation=IsolationLevel.CONTAINER)
        )
