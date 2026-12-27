# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey loop submit` (#610): one pinned run, and how it ended."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from typer.testing import CliRunner

from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.interfaces.loop_submit_command_interface import (
    LoopSubmitCommandInterface,
)
from vibey.cli.engine.services.interfaces.loop_support_interface import LoopSupportInterface
from vibey.cli.engine.services.loop_submit_command import LoopSubmitCommand
from vibey.cli.engine.services.loop_support import LoopSupport
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.engine_invocation_settings import (
    EngineInvocationSettings,
)
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
RUN_ID = UUID("00000000-0000-0000-0000-000000000610")
URL = "amqp://u:p@h:5672/"
BUS = {"VIBEY_BUS_AMQP_URL": URL}


class Clock:
    def now(self) -> datetime:
        return NOW


class Narrating(InMemoryLoopClient):
    """The scripted client, saying its progress lines before it answers."""

    lines: tuple[str, ...] = ()

    async def submit_and_wait(self, request: Any, **waits: Any) -> RunResult:
        for seq, line in enumerate(self.lines, start=1):
            waits["on_progress"](RunProgress(run_id=request.run_id, seq=seq, line=line))
        return await super().submit_and_wait(request, **waits)


class Composition:
    """The composition seam, handing out one scripted client."""

    def __init__(self, client: InMemoryLoopClient, *, error: Exception | None = None) -> None:
        self.client = client
        self.error = error
        self.settings: EngineInvocationSettings | None = None
        self.closed = False

    def __call__(self, *, settings: EngineInvocationSettings, clock: Clock) -> "Composition":
        self.settings = settings
        return self

    async def open(self) -> InMemoryLoopClient:
        if self.error is not None:
            raise self.error
        await self.client.start()
        return self.client

    async def aclose(self) -> None:
        self.closed = True


def result(status: RunStatus, *, exit_code: int | None = None, detail: str = "") -> RunResult:
    return RunResult(
        run_id=RUN_ID,
        status=status,
        exit_code=exit_code,
        meta_status=None,
        started_at=None,
        finished_at=NOW,
        detail=detail,
        stdout=None,
        stderr=None,
        cached_at=None,
    )


def client(scripted: RunResult | None, *lines: str) -> Narrating:
    fake = Narrating(clock=Clock(), results={} if scripted is None else {RUN_ID: scripted})
    fake.lines = lines
    return fake


async def submit(
    composition: Composition,
    tmp_path: Path,
    *,
    engine: str = "claudeloop",
    environ: dict[str, str] | None = None,
) -> int:
    command = LoopSubmitCommand(
        environ=BUS if environ is None else environ,
        clock=Clock(),
        compose=composition,
        run_ids=lambda: RUN_ID,
        project_dir=lambda: tmp_path,
    )
    return await command.run(
        engine=engine,
        prompt_file=tmp_path / "plan.md",
        cwd=tmp_path,
        model="m1",
        timeout_seconds=90,
    )


async def test_one_pinned_run_is_sent_as_declared(tmp_path: Path) -> None:
    fake = client(result(RunStatus.EXITED, exit_code=0))
    composition = Composition(fake)

    assert await submit(composition, tmp_path) == 0

    (request,) = fake.submitted
    assert (request.loop_id, request.engine_id, request.model_pin) == (
        Loop.PAIDLOOP,
        "claudeloop",
        "m1",
    )
    assert request.args == ("run", str(tmp_path.resolve() / "plan.md"))
    assert request.cwd == str(tmp_path.resolve())
    assert request.run_dir == f".claudeloop/runs/{RUN_ID}"
    assert (request.deadline_seconds, request.caller) == (90, "vibey loop submit")
    assert (request.start_by - request.requested_at).total_seconds() == 3600
    assert request.capture_output is False
    assert composition.closed


async def test_the_projects_own_file_is_read(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text('[project]\nname = "x"\n[bus]\nprefix = "team"\n')
    composition = Composition(client(result(RunStatus.EXITED, exit_code=0)))

    assert await submit(composition, tmp_path) == 0
    assert composition.settings is not None
    assert composition.settings.prefix == "team"


async def test_the_runs_own_code_and_live_progress(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    composition = Composition(client(result(RunStatus.EXITED, exit_code=3), "one", "two"))

    assert await submit(composition, tmp_path, engine="gptossloop") == 3
    assert capsys.readouterr().out == "one\ntwo\n"


async def test_a_saturated_loop_exits_75(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    composition = Composition(client(None))

    assert await submit(composition, tmp_path) == 75
    assert "no scripted result" in capsys.readouterr().err
    assert composition.closed


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (RunStatus.UNROUTABLE, 69),
        (RunStatus.ABANDONED, 1),
        (RunStatus.REJECTED, 1),
        (RunStatus.SUPERSEDED, 1),
        (RunStatus.DEADLINE_EXCEEDED, 1),
        (RunStatus.DEAD_LETTERED, 1),
        (RunStatus.EXITED, 1),
    ],
)
async def test_every_other_ending_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: RunStatus, code: int
) -> None:
    composition = Composition(client(result(status, detail="no seat for it")))

    assert await submit(composition, tmp_path) == code
    assert "no seat for it" in capsys.readouterr().err


@pytest.mark.parametrize("error", [AmqpNotConnected("refused"), ValueError("refused")])
async def test_a_bus_that_fails_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    composition = Composition(client(None), error=error)

    assert await submit(composition, tmp_path) == 1
    assert "the loop bus failed: refused" in capsys.readouterr().err
    assert composition.closed


@pytest.mark.parametrize("engine", ["bogus", "claudeloop-local-nope"])
async def test_an_unknown_engine_is_bad_usage(tmp_path: Path, engine: str) -> None:
    composition = Composition(client(None))

    assert await submit(composition, tmp_path, engine=engine) == 2
    assert composition.settings is None


async def test_no_url_names_both_remedies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    composition = Composition(client(None))

    assert await submit(composition, tmp_path, environ={}) == 2
    message = capsys.readouterr().err
    assert "export VIBEY_BUS_AMQP_URL=" in message
    assert "export VIBEY_ENGINE_INVOCATION=subprocess" in message
    assert composition.settings is None


@pytest.mark.parametrize("cwd", [[], ["--cwd", "."]])
def test_the_command_line_reaches_the_command(cwd: list[str]) -> None:
    ran = CliRunner().invoke(Main.app, ["loop", "submit", "plan.md", "--engine", "bogus", *cwd])

    assert ran.exit_code == 2
    assert "unknown engine 'bogus'" in ran.output


def test_the_group_alone_prints_its_help() -> None:
    ran = CliRunner().invoke(Main.app, ["loop"])

    assert ran.exit_code == 0
    assert "submit" in ran.output


def test_the_classes_satisfy_their_interfaces() -> None:
    assert isinstance(LoopSupport.submit_instance(), LoopSubmitCommandInterface)
    assert isinstance(LoopSupport(), LoopSupportInterface)


async def test_the_composition_opens_one_client_on_its_own_connection() -> None:
    made: list[tuple[AmqpSettings, InMemoryAmqpClient]] = []

    def factory(settings: AmqpSettings) -> InMemoryAmqpClient:
        made.append((settings, InMemoryAmqpClient()))
        return made[-1][1]

    composition = LoopClientComposition(
        settings=EngineInvocationSettings(amqp_url=URL, vhost="work"),
        clock=Clock(),
        amqp_factory=factory,
    )
    await composition.aclose()

    first = await composition.open()

    assert await composition.open() is first
    ((settings, _),) = made
    assert settings.url == URL + "work"
    assert settings.connection_name == "vibey.loop.client"
    await composition.aclose()
    await composition.aclose()


@pytest.mark.parametrize(
    ("url", "vhost", "expected"),
    [
        (URL, "/", URL),
        (URL, "a/b", URL + "a%2Fb"),
        (URL + "own", "work", URL + "own"),
    ],
)
async def test_the_connection_carries_the_declared_vhost(
    url: str, vhost: str, expected: str
) -> None:
    seen: list[str] = []

    def factory(settings: AmqpSettings) -> InMemoryAmqpClient:
        seen.append(settings.url)
        return InMemoryAmqpClient()

    composition = LoopClientComposition(
        settings=EngineInvocationSettings(amqp_url=url, vhost=vhost),
        clock=Clock(),
        amqp_factory=factory,
    )
    await composition.open()
    await composition.aclose()

    assert seen == [expected]
