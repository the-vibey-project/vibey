# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A pinned command through a loop (vibey#597, ADR-0046 §3)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.interfaces.async_subprocess_executor_interface import (
    AsyncSubprocessExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.loop_command_executor import LoopCommandExecutor

NOW = datetime(2026, 9, 22, 12, tzinfo=UTC)
RUN_ID = uuid4()


class Clock:
    def now(self) -> datetime:
        return NOW


def result(**changes: object) -> RunResult:
    base = RunResult(
        run_id=RUN_ID,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="ran long",
        stdout="ok",
        stderr="",
        cached_at=None,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def executor(client: InMemoryLoopClient) -> LoopCommandExecutor:
    return LoopCommandExecutor(
        loop_id=Loop.SOVEREIGNLOOP,
        engine_id="gptossloop",
        client=client,
        config=LoopConfig(),
        clock=Clock(),
        caller="w1",
        cwd="/work",
        run_ids=lambda: RUN_ID,
    )


async def test_a_pinned_run_captures_output_and_carries_no_route_dir_or_supersede() -> None:
    client = InMemoryLoopClient(clock=Clock(), results={RUN_ID: result()})

    done = await executor(client).execute(("gptossloop", "design"))

    assert (done.returncode, done.stdout, done.stderr) == (0, "ok", "")
    [request] = client.submitted
    assert request.args == ("gptossloop", "design")
    assert request.route_id is None and request.run_dir is None and request.supersedes is None
    assert request.capture_output is True and request.purpose is RunPurpose.RUN
    assert request.deadline_seconds == LoopConfig().run_deadline_seconds
    assert request.start_by == NOW + timedelta(seconds=LoopConfig().run_queue_wait_seconds)


@pytest.mark.parametrize(
    ("changes", "stderr"),
    [
        (
            {"status": RunStatus.DEADLINE_EXCEEDED, "exit_code": None, "stderr": None},
            "the sovereignloop run ended deadline_exceeded: ran long",
        ),
        (
            {"exit_code": None, "stderr": "boom"},
            "boom\nthe sovereignloop run ended exited: ran long",
        ),
    ],
)
async def test_a_run_without_an_exit_code_of_its_own_is_a_failure(
    changes: dict[str, object], stderr: str
) -> None:
    client = InMemoryLoopClient(clock=Clock(), results={RUN_ID: result(**changes)})

    done = await executor(client).execute(("gptossloop", "design"))

    assert (done.returncode, done.stderr) == (1, stderr)


async def test_a_saturated_submission_propagates_unchanged() -> None:
    with pytest.raises(EngineQueueSaturated):
        await executor(InMemoryLoopClient(clock=Clock())).execute(("gptossloop", "design"))


def test_it_satisfies_the_existing_ports() -> None:
    built = executor(InMemoryLoopClient(clock=Clock()))

    assert isinstance(built, AsyncSubprocessExecutorInterface)
    assert isinstance(built, CommandExecutorInterface)
