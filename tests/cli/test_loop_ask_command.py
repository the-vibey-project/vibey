# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey loop ask` (#612): one question on a sovereignloop seat, and whether one can answer."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.loops import FakeModelRuntime
from tests.fakes.process import FakeExecutableLocator, ScriptedProcess, ScriptedProcessSpawner
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.loop_service_composition import LoopServiceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.interfaces.loop_ask_command_interface import (
    LoopAskCommandInterface,
)
from vibey.cli.engine.services.loop_ask_command import LoopAskCommand
from vibey.cli.engine.services.loop_support import LoopSupport
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.loop_readiness import LoopReadiness

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
RUN_ID = UUID("00000000-0000-0000-0000-000000000612")
BUS = {"VIBEY_BUS_AMQP_URL": "amqp://u:p@h:5672/"}
PROJECT = '[project]\nname = "ask"\n'
MODEL = "gpt-oss:20b"
MODELS = f'[loop_services.sovereignloop]\nmodels = ["{MODEL}"]\ndefault_model = "{MODEL}"\n'
NAMES = RunQueueNames()
SOVEREIGN = Loop.SOVEREIGNLOOP


class Borrowed:
    """The service's broker, lent to a caller: closing the caller leaves it open."""

    def __init__(self, amqp: InMemoryAmqpClient) -> None:
        self._amqp = amqp

    def __getattr__(self, name: str) -> Any:
        return getattr(self._amqp, name)

    async def close(self) -> None:
        return None


def files(tmp_path: Path) -> dict[str, Path]:
    made = {}
    for key, name in (("system_file", "s"), ("user_file", "u"), ("schema_file", "j")):
        made[key] = tmp_path / name
        made[key].write_text("{}", encoding="utf-8")
    return made


def command(tmp_path: Path, amqp: InMemoryAmqpClient, **over: Any) -> LoopAskCommand:
    (tmp_path / "vibey.toml").write_text(PROJECT + MODELS, encoding="utf-8")

    def compose(**given: Any) -> LoopClientComposition:
        return LoopClientComposition(amqp_factory=lambda settings: Borrowed(amqp), **given)

    fields: dict[str, Any] = {
        "environ": BUS,
        "clock": SystemClock(),
        "compose": compose,
        "run_ids": lambda: RUN_ID,
        "project_dir": lambda: tmp_path,
    }
    fields.update(over)
    return LoopAskCommand(**fields)


async def ask(subject: LoopAskCommand, tmp_path: Path, **over: Any) -> int:
    given: dict[str, Any] = {
        "model": MODEL,
        **files(tmp_path),
        "num_ctx": 4096,
        "num_predict": 100,
        "think": "low",
        "timeout_seconds": 10,
    }
    given.update(over)
    return await subject.run(**given)


class Served:
    """A real loop service over an in-memory broker, its runner scripted."""

    def __init__(self, tmp_path: Path, stdout: bytes, *, exit_code: int = 0) -> None:
        self.amqp = InMemoryAmqpClient()
        self.spawner = ScriptedProcessSpawner(
            {
                ("gptossloop",): lambda: ScriptedProcess(
                    lines=(stdout,), stderr=b"HTTP 400: too long", exit_code=exit_code
                )
            }
        )
        self.composition = LoopServiceComposition(
            config=Config.load_config_from_string(
                f'{PROJECT}[loop_services]\nstate_dir = "{tmp_path / "state"}"\n{MODELS}'
            ),
            environ=BUS,
            clock=SystemClock(),
            instance="host-1",
            amqp_factory=lambda settings: self.amqp,
            runtime_factory=lambda *, base_url: FakeModelRuntime(),
            spawner=self.spawner,
            locator=FakeExecutableLocator({}),
        )

    async def __aenter__(self) -> "Served":
        self.process = await self.composition.build(
            loop_id=SOVEREIGN, role=LoopServiceRole.ALL, seats=(), capacity=None
        )
        await self.process.start()
        return self

    async def __aexit__(self, *error: object) -> None:
        await self.process.stop(grace_seconds=1.0)
        await self.composition.aclose()


async def test_a_question_runs_on_a_seat_and_its_reply_comes_back(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    async with Served(tmp_path, b'{"done_reason": "stop"}\n') as served:
        subject = command(tmp_path, served.amqp)
        assert isinstance(subject, LoopAskCommandInterface)
        assert await subject.check(model=MODEL) == 0

        assert await ask(subject, tmp_path) == 0

    # The service runs in this process, so its log lines share stdout.
    printed = capsys.readouterr().out.splitlines()
    (reply,) = [json.loads(line) for line in printed if line.startswith("{")]
    assert reply["response"] == {"done_reason": "stop"}
    assert (reply["loop_id"], reply["engine_id"], reply["model"]) == (
        "sovereignloop",
        "gptossloop",
        MODEL,
    )
    assert reply["run_id"] == str(RUN_ID) and reply["seat"]
    (spawn,) = served.spawner.spawns
    assert spawn.argv[:2] == ("gptossloop", "ask")
    assert spawn.argv[2:] == (
        "--system-file",
        "system.txt",
        "--user-file",
        "user.txt",
        "--schema-file",
        "schema.json",
        "--num-ctx",
        "4096",
        "--timeout",
        "10",
        "--num-predict",
        "100",
        "--think",
        "low",
    )
    # The working folder held the question only while it was asked.
    assert spawn.cwd is not None and not spawn.cwd.exists()


async def test_the_runners_refusal_is_this_commands_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    async with Served(tmp_path, b"", exit_code=65) as served:
        code = await ask(command(tmp_path, served.amqp), tmp_path, num_predict=None, think="")
    assert code == 65
    assert "HTTP 400: too long" in capsys.readouterr().err
    assert "--think" not in served.spawner.spawns[0].argv


async def test_a_reply_that_is_not_json_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    async with Served(tmp_path, b"not json\n") as served:
        assert await ask(command(tmp_path, served.amqp), tmp_path) == 1
    assert "not one JSON object" in capsys.readouterr().err


class Client:
    """A scripted loop client, composed in place of a broker."""

    def __init__(self, outcome: RunResult | Exception, *, accepted: bool = False) -> None:
        self.outcome = outcome
        self.accepted = accepted
        self.cwd = ""

    async def submit_and_wait(self, request: Any, **waits: Any) -> RunResult:
        self.cwd = request.cwd
        if isinstance(self.outcome, Exception):
            raise self.outcome
        if self.accepted:
            waits["on_accepted"](
                RunAccepted(RUN_ID, SOVEREIGN, "gptossloop", "s1", MODEL, "host", 1, NOW, 0.0)
            )
        return replace(self.outcome, run_id=request.run_id)


class Composed:
    def __init__(self, client: Client | None, *, error: Exception | None = None) -> None:
        self.client = client
        self.error = error
        self.closed = False

    def __call__(self, **given: Any) -> "Composed":
        return self

    async def open(self) -> Client:
        assert self.client is not None
        return self.client

    async def readiness(self) -> LoopReadiness:
        assert self.error is not None
        raise self.error

    async def aclose(self) -> None:
        self.closed = True


def result(status: RunStatus, *, stdout: str | None = None) -> RunResult:
    return RunResult(
        run_id=RUN_ID,
        status=status,
        exit_code=0 if status is RunStatus.EXITED else None,
        meta_status=None,
        started_at=None,
        finished_at=NOW,
        detail=f"detail: {status.value}",
        stdout=stdout,
        stderr=None,
        cached_at=None,
    )


async def test_a_reply_never_accepted_by_name_has_no_seat(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    composed = Composed(Client(result(RunStatus.EXITED, stdout="{}")))
    subject = command(tmp_path, InMemoryAmqpClient(), compose=composed)
    assert await ask(subject, tmp_path) == 0
    assert json.loads(capsys.readouterr().out)["seat"] is None
    assert composed.closed


@pytest.mark.parametrize(("status", "code"), [(RunStatus.UNROUTABLE, 69), (RunStatus.REJECTED, 1)])
async def test_a_run_that_did_not_exit_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: RunStatus, code: int
) -> None:
    subject = command(tmp_path, InMemoryAmqpClient(), compose=Composed(Client(result(status))))
    assert await ask(subject, tmp_path) == code
    assert f"detail: {status.value}" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("error", "code", "said"),
    [
        (EngineQueueSaturated(NOW, "busy"), 75, "busy"),
        (AmqpNotConnected("refused"), 1, "the loop bus failed: refused"),
    ],
)
async def test_a_bus_that_cannot_take_it_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], error: Exception, code: int, said: str
) -> None:
    subject = command(tmp_path, InMemoryAmqpClient(), compose=Composed(Client(error)))
    assert await ask(subject, tmp_path) == code
    assert said in capsys.readouterr().err


async def test_a_check_over_a_failing_bus_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    composed = Composed(None, error=AmqpNotConnected("refused"))
    subject = command(tmp_path, InMemoryAmqpClient(), compose=composed)
    assert await subject.check(model=MODEL) == 1
    assert "the loop bus failed: refused" in capsys.readouterr().err
    assert composed.closed


async def test_the_working_folder_is_made_under_a_declared_root(tmp_path: Path) -> None:
    client = Client(result(RunStatus.EXITED, stdout="{}"))
    subject = command(tmp_path, InMemoryAmqpClient(), compose=Composed(client))
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "vibey.toml").write_text(
        f'{PROJECT}[loop_services]\nroot = "{root}"\n{MODELS}', encoding="utf-8"
    )
    assert await ask(subject, tmp_path) == 0
    assert Path(client.cwd).parent == root.resolve()


async def test_bad_usage_is_refused_before_the_broker(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    subject = command(tmp_path, InMemoryAmqpClient(), environ={})
    assert await subject.check(model=MODEL) == 2
    assert await ask(subject, tmp_path) == 2
    assert "VIBEY_BUS_AMQP_URL" in capsys.readouterr().err
    there = command(tmp_path, InMemoryAmqpClient())
    assert await ask(there, tmp_path, user_file=tmp_path / "absent") == 2
    assert "no such file" in capsys.readouterr().err


async def test_the_config_may_come_from_the_environment_alone(tmp_path: Path) -> None:
    subject = command(
        tmp_path, InMemoryAmqpClient(), project_dir=lambda: tmp_path / "nowhere", environ={}
    )
    assert await subject.check(model=MODEL) == 2


@pytest.mark.parametrize(
    ("queues", "model", "reason"),
    [
        ((), "other", "other is not a declared sovereignloop seat"),
        ((), MODEL, "no sovereignloop router is consuming"),
        (("intake",), MODEL, "no sovereignloop seat is consuming"),
        (("intake", "seat"), MODEL, None),
    ],
)
async def test_readiness_counts_consumers(
    queues: tuple[str, ...], model: str, reason: str | None
) -> None:
    amqp = InMemoryAmqpClient()
    names = {"intake": NAMES.intake_queue(SOVEREIGN), "seat": NAMES.seat_queue(SOVEREIGN, "s")}
    for queue in names.values():
        await amqp.declare_queue(queue)

    async def ignore(delivery: Any) -> None:
        return None

    for key in queues:
        await amqp.consume(names[key], prefetch=1, handler=ignore)
    said = await LoopReadiness(amqp=amqp, names=NAMES).unready_reason(
        SOVEREIGN, {"s": MODEL}, model
    )
    assert said is None if reason is None else said is not None and reason in said


async def test_a_check_with_no_service_says_nothing_can_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert await command(tmp_path, InMemoryAmqpClient()).check(model=MODEL) == 69
    assert "no sovereignloop router is consuming" in capsys.readouterr().err


def test_the_command_line_wires_both_forms() -> None:
    # No broker is named, so both real forms stop at their usage exit.
    cli = CliRunner(env={"VIBEY_BUS_AMQP_URL": None})
    LoopSupport.ask_instance.cache_clear()
    full = [
        "loop", "ask", "--model", "m", "--system-file", "s", "--user-file", "u",
        "--schema-file", "j", "--num-ctx", "10",
    ]  # fmt: skip
    for argv in (["loop", "ask", "--model", "m", "--check"], full):
        done = cli.invoke(Main.app, argv)
        assert done.exit_code == 2
        assert "VIBEY_BUS_AMQP_URL" in done.stderr
    missing = cli.invoke(Main.app, ["loop", "ask", "--model", "m"])
    assert missing.exit_code == 2
    assert "required without --check" in missing.stderr
    LoopSupport.ask_instance.cache_clear()


def test_the_default_command_is_built_once() -> None:
    LoopSupport.ask_instance.cache_clear()
    assert LoopSupport.ask_instance() is LoopSupport.ask_instance()
    assert isinstance(LoopSupport.ask_instance(), LoopAskCommand)
    LoopSupport.ask_instance.cache_clear()
