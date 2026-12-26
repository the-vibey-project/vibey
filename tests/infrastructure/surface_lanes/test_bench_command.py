# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`scripts/bench_surface_lanes.py`, through the composition it runs (#1020)."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

from tests.fakes.sockets import InMemoryRedis
from vibey.bootstrap.engine.services.interfaces.surface_lane_benchmark_command_interface import (
    SurfaceLaneBenchmarkCommandInterface,
)
from vibey.bootstrap.engine.services.surface_lane_benchmark_command import (
    SurfaceLaneBenchmarkCommand,
)
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "bench_surface_lanes.py"
ARGS = [
    "--cache-url",
    "redis://:hunter2@cache:6379/0",
    "--amqp-url",
    "amqp://vibey:hunter2@broker/",
    "--operations",
    "3",
    "--warmup",
    "1",
    "--concurrency",
    "1,2",
]


class Command:
    def __init__(self, **server: object) -> None:
        self.server = InMemoryRedis(password="hunter2", **server)  # type: ignore[arg-type]
        self.amqp = InMemoryAmqpClient()
        self.settings: list[AmqpSettings] = []
        self.out, self.err = io.StringIO(), io.StringIO()
        self.command = SurfaceLaneBenchmarkCommand(
            out=self.out,
            err=self.err,
            amqp_factory=self._amqp,
            connector=self.server.connector(),
            stream_connector=self.server.stream_connector(),
        )

    def _amqp(self, settings: AmqpSettings) -> InMemoryAmqpClient:
        self.settings.append(settings)
        return self.amqp


def test_the_report_goes_to_stdout() -> None:
    command = Command()

    assert command.command.run(ARGS) == 0

    report = json.loads(command.out.getvalue())
    assert set(report["modes"]["queue-hit"]) == {"1", "2"}
    assert [s.url for s in command.settings] == ["amqp://vibey:hunter2@broker/"]
    assert isinstance(command.command, SurfaceLaneBenchmarkCommandInterface)


def test_the_report_goes_to_a_file(tmp_path: Path) -> None:
    command = Command()
    target = tmp_path / "bench.json"

    assert command.command.run([*ARGS, "--out", str(target)]) == 0

    assert json.loads(target.read_text())["operations"] == 3
    assert command.out.getvalue() == ""


def test_a_failure_names_its_type_and_never_a_password() -> None:
    command = Command(refuse=ConnectionRefusedError("redis://:hunter2@cache refused"))

    assert command.command.run(ARGS) == 1

    assert command.err.getvalue() == "bench_surface_lanes: RedisError; nothing was recorded\n"
    assert command.out.getvalue() == ""


def test_the_script_offers_help() -> None:
    shown = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=True
    )
    assert "--amqp-url" in shown.stdout
