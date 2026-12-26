# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import inspect
import io
import json
import logging
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.fakes.qwenloop import ScriptedInferenceServer
from tests.infrastructure.qwenloop.fakes import CapabilityDocumentWriter, FakeOllamaProbe
from vibey.capabilities.runners.models.instruction_files import InstructionFiles
from vibey.capabilities.runners.models.mcp_server_spec import McpServerSpec
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.capabilities.runners.services.capability_listing import CapabilityListing
from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.repo_item import RepoItem
from vibey.domain.qwenloop.models.run_state import RunState
from vibey.domain.qwenloop.models.run_status import RunStatus
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer
from vibey.infrastructure.qwenloop.controllers.open_ai_compat_server import OpenAICompatServer
from vibey.infrastructure.qwenloop.models.dispatch_benchmark_result import DispatchBenchmarkResult
from vibey.infrastructure.qwenloop.models.profiles import Profiles
from vibey.infrastructure.qwenloop.services.capability_loader import CapabilityLoader
from vibey.infrastructure.qwenloop.services.sandbox_tools import SandboxTools

runner = CliRunner()


def test_server_benchmark_persists_measured_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "http://model/v1", False, True)

    class Server:
        def inspect(self, _profile: object) -> ServerInfo:
            return info

        async def health(self, _info: ServerInfo) -> bool:
            return True

    result = DispatchBenchmarkResult("hybrid", 1.0, 2.0, None, 3, 2)

    class Benchmark:
        async def run(self, *_args: object, **_kwargs: object) -> DispatchBenchmarkResult:
            return result

        @staticmethod
        def save(value: DispatchBenchmarkResult, path: Path) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value.winner, encoding="utf-8")

    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config",
        lambda **_: QwenConfig(),
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (Server(), Profiles.PORTABLE),
    )
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.DispatchBenchmark", Benchmark)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.user_cache_path", lambda _name: tmp_path
    )
    response = runner.invoke(QwenloopApp.app, ["server", "benchmark"])
    assert response.exit_code == 0
    assert '"winner": "hybrid"' in response.stdout
    assert (tmp_path / "dispatch-benchmark.json").read_text(encoding="utf-8") == "hybrid"


def test_server_benchmark_starts_unhealthy_server(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    initial = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, False)
    ready = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, True)

    class Server:
        def inspect(self, _profile: object) -> ServerInfo:
            return initial

        async def health(self, _info: ServerInfo) -> bool:
            return False

        async def start(self, _profile: object) -> ServerInfo:
            return ready

    class Benchmark:
        async def run(self, *_args: object, **_kwargs: object) -> DispatchBenchmarkResult:
            return DispatchBenchmarkResult("direct", 2.0, 1.0, None, 1, 1)

        @staticmethod
        def save(_value: DispatchBenchmarkResult, _path: Path) -> None:
            return None

    async def wait(_server: object, info: ServerInfo, *, timeout_seconds: int) -> ServerInfo:
        assert timeout_seconds == QwenConfig().startup_timeout_seconds
        return info

    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config",
        lambda **_: QwenConfig(),
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (Server(), Profiles.PORTABLE),
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._wait_until_ready", wait
    )
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.DispatchBenchmark", Benchmark)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.user_cache_path", lambda _name: tmp_path
    )
    assert runner.invoke(QwenloopApp.app, ["server", "benchmark"]).exit_code == 0


def test_server_benchmark_reports_runtime_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    class Benchmark:
        async def run(self, *_args: object, **_kwargs: object) -> DispatchBenchmarkResult:
            raise RuntimeError("model unavailable")

    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, True)

    class Server:
        def inspect(self, _profile: object) -> ServerInfo:
            return info

        async def health(self, _info: ServerInfo) -> bool:
            return True

    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config",
        lambda **_: QwenConfig(),
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (Server(), Profiles.PORTABLE),
    )
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.DispatchBenchmark", Benchmark)
    response = runner.invoke(QwenloopApp.app, ["server", "benchmark"])
    assert response.exit_code == 1
    assert "benchmark unavailable" in response.stderr


def test_version() -> None:
    """Asserts the CLI reports the package's own version, not a literal.

    Hardcoding it meant every release broke this test: the bump moves
    pyproject.toml and __init__.py, the literal stays behind, and CI fails on
    `assert "0.1.0" in "qwenloop 0.2.0"` — a failure that says nothing about the
    CLI and everything about the test.
    """
    result = runner.invoke(QwenloopApp.app, ["--version"])
    assert result.exit_code == 0
    assert VibeyVersion.CURRENT in result.stdout


def test_union_commands_are_present() -> None:
    result = runner.invoke(QwenloopApp.app, ["--help"])
    assert result.exit_code == 0
    for command in ("run", "resume", "doctor", "cloud", "api", "voice", "model", "server"):
        assert command in result.stdout


def test_model_list_does_not_download() -> None:
    listed = runner.invoke(QwenloopApp.app, ["model", "list"])
    assert listed.exit_code == 0
    assert "Q5_K_M" in listed.stdout


def test_local_equivalent() -> None:
    result = runner.invoke(QwenloopApp.app, ["cloud"])
    assert result.exit_code == 0
    assert "local qwenloop equivalent" in result.stdout


def test_identity_usage_and_controls(tmp_path: Path) -> None:
    assert runner.invoke(QwenloopApp.app, ["whoami"]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, ["usage", "--cwd", str(tmp_path)]).exit_code == 0
    run_id = "abc"
    assert runner.invoke(QwenloopApp.app, ["stop", run_id, "--cwd", str(tmp_path)]).exit_code == 0
    assert (
        runner.invoke(QwenloopApp.app, ["wind-down", run_id, "--cwd", str(tmp_path)]).exit_code == 0
    )
    assert (
        runner.invoke(
            QwenloopApp.app, ["prompt", run_id, "hello", "--cwd", str(tmp_path)]
        ).exit_code
        == 0
    )
    inbox = tmp_path / ".qwenloop" / "runs" / run_id / "control" / "inbox"
    assert len(list(inbox.glob("*.json"))) == 3


def test_controls_are_named_by_the_time_they_were_sent(tmp_path: Path) -> None:
    ticks = iter(range(1_000, 1_003))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "vibey.cli.qwenloop.controllers.qwenloop_app.time.time_ns", lambda: next(ticks)
        )
        for arguments in (["prompt", "abc", "first"], ["stop", "abc"], ["prompt", "abc", "second"]):
            assert (
                runner.invoke(QwenloopApp.app, [*arguments, "--cwd", str(tmp_path)]).exit_code == 0
            )
    inbox = tmp_path / ".qwenloop" / "runs" / "abc" / "control" / "inbox"
    files = sorted(inbox.glob("*.json"))
    assert [path.name[:20] for path in files] == [f"{tick:020d}" for tick in range(1_000, 1_003)]
    assert [json.loads(path.read_text(encoding="utf-8")) for path in files] == [
        {"type": "prompt", "text": "first"},
        {"type": "stop"},
        {"type": "prompt", "text": "second"},
    ]


def test_model_inspection_validation_and_remove(tmp_path: Path) -> None:
    assert runner.invoke(QwenloopApp.app, ["model", "inspect"]).exit_code == 0
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "vibey.infrastructure.qwenloop.repositories.model_cache.ModelCache.verify",
            lambda *_args: (_ for _ in ()).throw(FileNotFoundError("missing")),
        )
        assert runner.invoke(QwenloopApp.app, ["model", "verify"]).exit_code != 0
    assert runner.invoke(QwenloopApp.app, ["model", "remove", "portable"]).exit_code != 0
    assert runner.invoke(QwenloopApp.app, ["model", "remove", "portable", "--yes"]).exit_code == 0
    bf16 = runner.invoke(QwenloopApp.app, ["model", "install", "--profile", "nvidia-bf16"])
    assert bf16.exit_code == 0
    assert "BF16" in bf16.stdout


def test_server_and_tool_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, True, 1)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return info

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            return info

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

        async def stop(self, _info):  # type: ignore[no-untyped-def]
            return None

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.VllmServer", Server)
    assert runner.invoke(QwenloopApp.app, ["server", "status"]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, ["server", "start"]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, ["server", "stop"]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, ["tool", "approve", "read_file"]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, ["tool", "deny", "shell"]).exit_code == 0


def test_doctor_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    assert runner.invoke(QwenloopApp.app, ["doctor"]).exit_code == 1
    monkeypatch.setattr("shutil.which", lambda _name: "/bin/tool")
    assert runner.invoke(QwenloopApp.app, ["doctor"]).exit_code == 0


@pytest.mark.parametrize(
    ("status", "expected"),
    [(RunStatus.COMPLETED, 0), (RunStatus.WINDING_DOWN, 75), (RunStatus.FAILED, 1)],
)
def test_run_statuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, status: RunStatus, expected: int
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            return RunState(str(kwargs["run_id"]), status=status)

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", FakeRunner)
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)])
    assert result.exit_code == expected


def test_run_start_and_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("missing")

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)])
    assert result.exit_code == 1
    assert "unavailable" in result.stderr


@pytest.mark.parametrize("flag", ["--desktop-notifications", "--no-desktop-notifications"])
def test_run_still_accepts_the_retired_desktop_notifications_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, flag: str
) -> None:
    """The OS desktop channel is retired (ADR-0108 amendment); the flag is accepted and ignored so an
    older script or editor integration that passes it is not broken by an unknown option."""
    plan = tmp_path / "plan.md"
    plan.write_text("do it")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("missing")

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path), flag])
    assert result.exit_code == 1, result.output
    assert "unavailable" in result.stderr


def test_run_waits_for_new_server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, False, 1)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            return info

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **_kwargs):  # type: ignore[no-untyped-def]
            return RunState("run", status=RunStatus.COMPLETED)

    async def ready(_server, value, **_kwargs):  # type: ignore[no-untyped-def]
        return value

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", FakeRunner)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._wait_until_ready", ready
    )
    assert runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)]).exit_code == 0


def test_server_start_reports_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    class Server:
        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("missing runtime")

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    result = runner.invoke(QwenloopApp.app, ["server", "start", "--backend", "llama.cpp"])
    assert result.exit_code == 1
    assert "unavailable" in result.stderr


def test_turn_worker_requires_explicit_rabbitmq_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config",
        lambda **_: QwenConfig(),
    )
    result = runner.invoke(QwenloopApp.app, ["server", "turn-worker"])
    assert result.exit_code == 2
    assert "requires turn_dispatch_mode" in result.stderr


def test_turn_worker_hosts_a_healthy_server(monkeypatch: pytest.MonkeyPatch) -> None:
    config = QwenConfig(turn_dispatch_mode="rabbitmq", turn_queue_url="amqp://broker")
    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return info

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class Worker:
        seen: tuple[str, ServerInfo] | None = None

        def __init__(self, url: str, *, request_queue: str) -> None:
            self.url = url
            self.request_queue = request_queue

        async def serve(self, _server, value):  # type: ignore[no-untyped-def]
            Worker.seen = (self.url, value)

    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config", lambda **_: config
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (Server(), Profiles.PORTABLE),
    )
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.RabbitMqTurnWorker", Worker)
    result = runner.invoke(QwenloopApp.app, ["server", "turn-worker"])
    assert result.exit_code == 0
    assert Worker.seen == ("amqp://broker", info)


def test_turn_worker_starts_server_and_reports_worker_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = QwenConfig(turn_dispatch_mode="rabbitmq", turn_queue_url="amqp://broker")
    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, False)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return False

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            return info

    class Worker:
        def __init__(self, _url: str, *, request_queue: str) -> None:
            pass

        async def serve(self, _server, _info):  # type: ignore[no-untyped-def]
            raise RuntimeError("broker unavailable")

    async def ready(_server, value, **_kwargs):  # type: ignore[no-untyped-def]
        return value

    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._load_config", lambda **_: config
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (Server(), Profiles.PORTABLE),
    )
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._wait_until_ready", ready
    )
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.RabbitMqTurnWorker", Worker)
    result = runner.invoke(QwenloopApp.app, ["server", "turn-worker"])
    assert result.exit_code == 1
    assert "turn worker unavailable" in result.stderr


def test_server_stop_when_nothing_is_running(monkeypatch: pytest.MonkeyPatch) -> None:
    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.VllmServer", Server)
    result = runner.invoke(QwenloopApp.app, ["server", "stop"])
    assert result.exit_code == 0
    assert "not running" in result.stdout


def test_wait_until_ready_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, False, None)

    class Healthy:
        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    assert asyncio.run(QwenloopApp._wait_until_ready(Healthy(), info, timeout_seconds=1)) is info

    class Unhealthy:
        async def health(self, _info):  # type: ignore[no-untyped-def]
            return False

    with pytest.raises(TimeoutError):
        asyncio.run(QwenloopApp._wait_until_ready(Unhealthy(), info, timeout_seconds=0))

    class EventuallyHealthy:
        def __init__(self) -> None:
            self.calls = 0

        async def health(self, _info):  # type: ignore[no-untyped-def]
            self.calls += 1
            return self.calls == 2

    assert (
        asyncio.run(QwenloopApp._wait_until_ready(EventuallyHealthy(), info, timeout_seconds=1))
        is info
    )

    dead = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, False, 999)

    def missing(_pid, _signal):  # type: ignore[no-untyped-def]
        raise ProcessLookupError

    monkeypatch.setattr(os, "kill", missing)
    with pytest.raises(RuntimeError, match="exited"):
        asyncio.run(QwenloopApp._wait_until_ready(Unhealthy(), dead, timeout_seconds=1))


def test_portable_install_is_explicit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    target = tmp_path / "model.gguf"
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.repositories.model_cache.ModelCache.install",
        lambda *_args: target,
    )
    result = runner.invoke(QwenloopApp.app, ["model", "install", "--profile", "portable"])
    assert result.exit_code == 0
    assert str(target) in result.stdout


def test_portable_install_reports_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args):  # type: ignore[no-untyped-def]
        raise ValueError("bad artifact")

    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.repositories.model_cache.ModelCache.install", fail
    )
    result = runner.invoke(QwenloopApp.app, ["model", "install", "--profile", "portable"])
    assert result.exit_code != 0


def test_remove_existing_profile_is_recoverable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "models" / "portable"
    target.mkdir(parents=True)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.user_cache_path", lambda _name: tmp_path
    )
    result = runner.invoke(QwenloopApp.app, ["model", "remove", "portable", "--yes"])
    assert result.exit_code != 0
    assert "Trash" in result.output


def test_entry_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each console script runs the one command line as its own engine (ADR-0064)."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    called: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QwenloopApp, "app", lambda prog_name: called.append((prog_name, QwenloopApp._identity.name))
    )
    monkeypatch.setattr(QwenloopApp, "_identity", QwenloopApp._identity)
    assert QwenloopApp._nvidia_vram() == 0
    QwenloopApp.gptoss_main()
    QwenloopApp.main()
    assert called == [("gptossloop", "gptossloop"), ("qwenloop", "qwenloop")]


def test_nvidia_vram_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    import platform
    import shutil
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    class Result:
        stdout = "40960\n2048\n"

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/nvidia-smi")
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: Result())
    assert QwenloopApp._nvidia_vram() == 40960 * 1024 * 1024


def test_nvidia_vram_probe_without_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    import platform
    import shutil

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert QwenloopApp._nvidia_vram() == 0


@pytest.mark.parametrize("failure", [OSError("missing"), ValueError("bad")])
def test_nvidia_vram_probe_failure(monkeypatch: pytest.MonkeyPatch, failure: Exception) -> None:
    import platform
    import shutil
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/nvidia-smi")

    def fail(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise failure

    monkeypatch.setattr(subprocess, "run", fail)
    assert QwenloopApp._nvidia_vram() == 0


def test_run_rejects_storm_with_plan(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--storm"])
    assert result.exit_code != 0
    assert "not both" in result.output


def test_run_requires_plan_when_not_storm() -> None:
    result = runner.invoke(QwenloopApp.app, ["run"])
    assert result.exit_code != 0
    assert "PLAN is required" in result.output


def test_discover_storm_repos_filters_uncloned_and_handles_gh_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.infrastructure.qwenloop.services.github import Github

    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b").mkdir()  # not cloned: no .git
    monkeypatch.setattr(Github, "list_repo_names", lambda _owner: ["a", "b", "c"])
    assert QwenloopApp._discover_storm_repos("owner", tmp_path) == ["a"]
    monkeypatch.setattr(Github, "list_repo_names", lambda _owner: None)
    assert QwenloopApp._discover_storm_repos("owner", tmp_path) == []


def test_storm_sweep_reports_per_repo_status_and_tally(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b" / ".git").mkdir(parents=True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            status = RunStatus.COMPLETED if kwargs["cwd"].name == "a" else RunStatus.FAILED
            return RunState(str(kwargs["run_id"]), status=status, turns=3)

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", FakeRunner)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_repo_names",
        lambda _owner: ["a", "b"],
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )

    result = runner.invoke(
        QwenloopApp.app,
        [
            "run",
            "--storm",
            "--owner",
            "acme",
            "--repos-root",
            str(tmp_path),
            "--max-attempts",
            "1",
        ],
    )
    assert result.exit_code == 0
    assert "a\tcompleted\t3" in result.stdout
    assert "b\tfailed\t3" in result.stdout
    assert "qwenstorm complete: 1/2 repos completed" in result.stdout


def test_tracked_repository_context_names_the_real_stack(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    class Result:
        returncode = 0
        stdout = "pyproject.toml\0src/app.py\0tests/test_app.py\0"
        stderr = ""

    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: Result())
    context = QwenloopApp._tracked_repository_context(Path("/repo"))
    assert "pyproject.toml" in context
    assert "no tracked Go manifest" in context
    assert "Python is part" in context


def test_tracked_repository_context_preserves_a_tracked_go_stack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    class Result:
        returncode = 0
        stdout = "go.mod\0internal/main.go\0"
        stderr = ""

    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: Result())
    context = QwenloopApp._tracked_repository_context(Path("/repo"))
    assert "go.mod" in context
    assert "no tracked Go manifest" not in context
    assert "Python is part" not in context


@pytest.mark.parametrize(
    "result",
    [
        subprocess.CompletedProcess([], 1, "", "not a repository"),
        subprocess.CompletedProcess([], 0, "", ""),
    ],
)
def test_tracked_repository_context_handles_missing_facts(
    monkeypatch: pytest.MonkeyPatch, result: subprocess.CompletedProcess[str]
) -> None:
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: result)
    context = QwenloopApp._tracked_repository_context(Path("/repo"))
    assert "inspect the repository" in context or "no tracked files" in context


def test_tracked_repository_context_handles_probe_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    def fail(*_args, **_kwargs):
        raise OSError("git missing")

    monkeypatch.setattr(subprocess, "run", fail)
    assert "probe unavailable" in QwenloopApp._tracked_repository_context(Path("/repo"))


def test_tracked_repository_context_handles_missing_git(monkeypatch: pytest.MonkeyPatch) -> None:
    import shutil

    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert "git is not installed" in QwenloopApp._tracked_repository_context(Path("/repo"))


def test_storm_retries_a_failed_item_until_it_converges(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    calls = 0

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            nonlocal calls
            calls += 1
            status = RunStatus.FAILED if calls == 1 else RunStatus.COMPLETED
            return RunState(str(kwargs["run_id"]), status=status, turns=2)

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", FakeRunner)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: [RepoItem(1, "fix", "")],
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: [],
    )

    result = runner.invoke(
        QwenloopApp.app,
        [
            "run",
            "--storm",
            "--repos-root",
            str(tmp_path),
            "--repo",
            "a",
            "--max-attempts",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    assert calls == 2
    assert "a issue#1\tattempt 1/2\tfailed\t2" in result.stdout
    assert "a issue#1\tcompleted\t2 (attempt 2/2)" in result.stdout
    assert "qwenstorm complete: 1/1 repos completed (1/1 items completed)" in result.stdout


def test_storm_reports_failed_turns_for_the_current_item(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    outcomes = iter(
        [
            (RunStatus.COMPLETED, 4),
            (RunStatus.FAILED, 2),
            (RunStatus.FAILED, 3),
        ]
    )

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            status, turns = next(outcomes)
            return RunState(str(kwargs["run_id"]), status=status, turns=turns)

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", FakeRunner)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: [RepoItem(1, "first", ""), RepoItem(2, "second", "")],
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: [],
    )

    result = runner.invoke(
        QwenloopApp.app,
        [
            "run",
            "--storm",
            "--repos-root",
            str(tmp_path),
            "--repo",
            "a",
            "--max-attempts",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "a issue#2\tfailed\t5" in result.stdout
    assert "a issue#2\tfailed\t9" not in result.stdout
    assert "a\tfailed\t9" in result.stdout


def test_storm_reports_a_successful_empty_backlog_without_starting_a_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: [],
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: [],
    )

    result = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"]
    )
    assert result.exit_code == 0
    assert "a\tno-open-items\t0" in result.stdout
    assert "qwenstorm complete: 1/1 repos completed (0/0 items completed)" in result.stdout


def test_storm_skips_repo_not_cloned_locally(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_repo_names", lambda _owner: []
    )
    result = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "missing"]
    )
    assert result.exit_code == 0
    assert "skip missing: not cloned" in result.stdout
    assert "qwenstorm complete: 0/0 repos completed" in result.stdout


def test_storm_continues_past_unavailable_repo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b" / ".git").mkdir(parents=True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("no runtime")

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )

    result = runner.invoke(
        QwenloopApp.app,
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--repo", "b"],
    )
    assert result.exit_code == 0
    assert "a\tunavailable\tno runtime" in result.stdout
    assert "b\tunavailable\tno runtime" in result.stdout
    assert "qwenstorm complete: 0/2 repos completed" in result.stdout


# --- openai-compat endpoint mode (Ollama first) -------------------------------------------

OLLAMA_MODELS = (
    b'{"object": "list", "data": [{"id": "gpt-oss:20b"}, '
    b'{"id": "hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE"}, {"id": "qwen3:14b"}, '
    b'{"id": "qwen2.5-coder:14b"}]}'
)


class FakeHttp:
    """`urlopen` for an Ollama-shaped endpoint. No socket is ever opened."""

    def __init__(self, models: bytes | BaseException = OLLAMA_MODELS) -> None:
        self.models = models
        self.urls: list[str] = []

    def __call__(self, request, timeout):  # type: ignore[no-untyped-def]
        del timeout
        self.urls.append(request.full_url)
        if isinstance(self.models, BaseException):
            raise self.models
        return _Body(self.models)


class _Body(io.BytesIO):
    status = 200


class RecordingRunner:
    """Stands in for AutonomousRunner and remembers what each run was handed."""

    calls: list[dict[str, object]] = []

    def __init__(self, server, _store, tools, *_args, **_kwargs):  # type: ignore[no-untyped-def]
        self.server = server
        self.tools = tools

    async def run(self, **kwargs):  # type: ignore[no-untyped-def]
        RecordingRunner.calls.append({**kwargs, "server": self.server, "tools": self.tools})
        return RunState(str(kwargs["run_id"]), status=RunStatus.COMPLETED, turns=2)


@pytest.fixture
def recording_runner(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    RecordingRunner.calls = []
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", RecordingRunner
    )
    return RecordingRunner.calls


def _no_managed_servers(monkeypatch: pytest.MonkeyPatch) -> None:
    class Forbidden:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            raise AssertionError("an endpoint run must never build a managed server")

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Forbidden)
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.VllmServer", Forbidden)


def test_run_attaches_to_the_endpoint_named_by_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, recording_runner: list[dict[str, object]]
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    http = FakeHttp()
    monkeypatch.setattr("urllib.request.urlopen", http)
    _no_managed_servers(monkeypatch)
    result = runner.invoke(
        QwenloopApp.app,
        ["run", str(plan), "--cwd", str(tmp_path), "--base-url", "http://127.0.0.1:11434/v1"],
    )
    assert result.exit_code == 0, result.output
    call = recording_runner[0]
    info = call["server_info"]
    assert isinstance(call["server"], OpenAICompatServer)
    assert isinstance(info, ServerInfo)
    assert (info.backend, info.model, info.owned) == (
        Backend.OPENAI_COMPAT,
        "qwen3:14b",
        False,
    )
    assert http.urls == ["http://127.0.0.1:11434/v1/models"]


def test_gptossloop_asks_for_gpt_oss_and_reads_only_its_own_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, recording_runner: list[dict[str, object]]
) -> None:
    """ADR-0064: the same runner as gptossloop asks an endpoint for gpt-oss:20b and reads
    GPTOSSLOOP_*; a QWENLOOP_MODEL set for qwenloop never changes what gptossloop runs."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.services.config_support import ConfigSupport

    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    http = FakeHttp()
    monkeypatch.setattr("urllib.request.urlopen", http)
    monkeypatch.setattr(QwenloopApp, "_identity", ConfigSupport.gptossloop())
    empty = tmp_path / "gptossloop.toml"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("GPTOSSLOOP_CONFIG", str(empty))
    monkeypatch.delenv("GPTOSSLOOP_MODEL", raising=False)
    monkeypatch.setenv("GPTOSSLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("QWENLOOP_MODEL", "qwen3:14b")
    _no_managed_servers(monkeypatch)
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)])
    assert result.exit_code == 0, result.output
    info = recording_runner[0]["server_info"]
    assert isinstance(info, ServerInfo)
    assert (info.backend, info.model) == (
        Backend.OPENAI_COMPAT,
        ConfigSupport.DEFAULT_ENDPOINT_MODEL,
    )
    version = runner.invoke(QwenloopApp.app, ["--version"])
    assert version.stdout.startswith("gptossloop ")


def test_run_attaches_through_the_environment_with_config_defaults(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    isolated_settings.write_text(
        'model = "qwen2.5-coder:14b"\nmax_turns = 7\ncontext_window = 8192\n', encoding="utf-8"
    )
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://gpu-box:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)]).exit_code == 0
    call = recording_runner[0]
    assert call["max_turns"] == 7
    profile = call["profile"]
    assert profile.context_window == 8192  # type: ignore[attr-defined]
    assert profile.repository == "http://gpu-box:11434/v1"  # type: ignore[attr-defined]


def test_run_flag_beats_config_for_max_turns(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    isolated_settings.write_text("max_turns = 7\n", encoding="utf-8")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = runner.invoke(
        QwenloopApp.app,
        [
            "run",
            str(plan),
            "--cwd",
            str(tmp_path),
            "--backend",
            "openai-compat",
            "--max-turns",
            "96",
        ],
    )
    assert result.exit_code == 0, result.output
    assert recording_runner[0]["max_turns"] == 96


def test_extreme_effort_uses_finite_ultra_budget_when_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    plan = tmp_path / "plan.md"
    plan.write_text("stabilize it")
    result = runner.invoke(
        QwenloopApp.app,
        [
            "run",
            str(plan),
            "--cwd",
            str(tmp_path),
            "--backend",
            "openai-compat",
            "--effort",
            "extreme",
        ],
    )
    assert result.exit_code == 0, result.output
    assert recording_runner[0]["max_turns"] == 120


def test_run_hands_the_declared_empty_reply_bound_to_the_runner(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    isolated_settings.write_text(
        "max_empty_reply_retries = 5\n"
        "max_recorded_argument_chars = 64\n"
        "empty_reply_reasoning_excerpt_chars = 32\n"
        "max_tool_result_chars = 16000\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = runner.invoke(
        QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path), "--backend", "openai-compat"]
    )
    assert result.exit_code == 0, result.output
    call = recording_runner[0]
    assert (
        call["max_empty_reply_retries"],
        call["max_recorded_argument_chars"],
        call["empty_reply_reasoning_excerpt_chars"],
        call["max_tool_result_chars"],
    ) == (5, 64, 32, 16000)


def test_storm_hands_the_declared_empty_reply_bound_to_every_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    isolated_settings.write_text(
        "max_empty_reply_retries = 0\nmax_recorded_argument_chars = 7\n"
        "empty_reply_reasoning_excerpt_chars = 0\nmax_tool_result_chars = 9\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )
    result = runner.invoke(
        QwenloopApp.app,
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--effort", "extreme"],
    )
    assert result.exit_code == 0, result.output
    assert recording_runner[0]["max_turns"] == 120
    assert [
        (
            call["max_empty_reply_retries"],
            call["max_recorded_argument_chars"],
            call["empty_reply_reasoning_excerpt_chars"],
            call["max_tool_result_chars"],
        )
        for call in recording_runner
    ] == [(0, 7, 0, 9)]


def test_run_fails_loudly_when_the_endpoint_lacks_the_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp(b'{"data": [{"id": "llama3:8b"}]}'))
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = runner.invoke(
        QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path), "--base-url", "http://h:1/v1"]
    )
    assert result.exit_code == 1
    assert "qwenloop unavailable: model 'qwen3:14b' is not served" in result.stderr
    assert "ollama pull qwen3:14b" in result.stderr


def test_bad_configuration_exits_2_naming_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("QWENLOOP_BASE_URL", "file:///etc/passwd")
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = runner.invoke(QwenloopApp.app, ["run", str(plan)])
    assert result.exit_code == 2
    assert "qwenloop configuration" in result.output
    assert "base_url must be an http" in result.output


def test_storm_sweeps_through_the_same_endpoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, recording_runner: list[dict[str, object]]
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b" / ".git").mkdir(parents=True)
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )
    result = runner.invoke(
        QwenloopApp.app,
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--repo", "b"],
    )
    assert result.exit_code == 0, result.output
    assert "qwenstorm complete: 2/2 repos completed" in result.stdout
    backends = {call["server_info"].backend for call in recording_runner}  # type: ignore[attr-defined]
    assert backends == {Backend.OPENAI_COMPAT}


def test_the_tools_table_bounds_every_run_and_storm_item(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    isolated_settings.write_text(
        '[tools]\nmax_search_matches = 7\nskip_dirs = ["vendor"]\n', encoding="utf-8"
    )
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )
    (tmp_path / "a" / ".git").mkdir(parents=True)
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)]).exit_code == 0
    storm = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"]
    )
    assert storm.exit_code == 0, storm.output
    expected = ToolLimits(max_search_matches=7, skip_dirs=("vendor",))
    assert len(recording_runner) == 2
    for call in recording_runner:
        tools = call["tools"]
        assert isinstance(tools, SandboxTools)
        assert tools.limits == expected


def test_doctor_passes_when_the_endpoint_serves_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("shutil.which", lambda _name: None)  # no llama-server, no vllm
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    result = runner.invoke(QwenloopApp.app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "backend: openai-compat (an OpenAI-compatible endpoint is configured)" in result.stdout
    assert "endpoint: http://127.0.0.1:11434/v1" in result.stdout
    assert "model: qwen3:14b ok" in result.stdout


def test_doctor_fails_loudly_when_the_endpoint_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: "/bin/tool")  # binaries do not rescue it
    monkeypatch.setattr(
        "urllib.request.urlopen", FakeHttp(urllib.error.URLError("Connection refused"))
    )
    result = runner.invoke(QwenloopApp.app, ["doctor", "--backend", "openai-compat"])
    assert result.exit_code == 1
    assert "endpoint: http://127.0.0.1:11434/v1" in result.stdout
    assert "model: qwen3:14b unavailable" in result.stdout
    assert "qwenloop doctor: openai-compat endpoint" in result.stderr
    assert "is unreachable (Connection refused)" in result.stderr


def test_doctor_fails_loudly_when_the_model_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    result = runner.invoke(
        QwenloopApp.app, ["doctor", "--base-url", "http://h:1/v1", "--model", "qwen2.5-coder:32b"]
    )
    assert result.exit_code == 1
    assert "'qwen2.5-coder:32b' is not served by http://h:1/v1" in result.stderr


def test_server_status_reports_the_endpoint_without_its_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QWENLOOP_API_KEY", "sk-very-secret")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    result = runner.invoke(QwenloopApp.app, ["server", "status", "--base-url", "http://h:1/v1"])
    assert result.exit_code == 0
    status = json.loads(result.stdout)
    assert status["backend"] == "openai-compat"
    assert status["healthy"] is True
    assert status["owned"] is False
    assert status["token"] == "<redacted>"
    assert "sk-very-secret" not in result.stdout

    monkeypatch.setattr("urllib.request.urlopen", FakeHttp(urllib.error.URLError("down")))
    down = json.loads(
        runner.invoke(QwenloopApp.app, ["server", "status", "--base-url", "http://h:1/v1"]).stdout
    )
    assert down["healthy"] is False


def test_server_status_shows_a_managed_servers_own_token(monkeypatch: pytest.MonkeyPatch) -> None:
    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, True, 1, "per-launch")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return info

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.LlamaCppServer", Server)
    status = json.loads(runner.invoke(QwenloopApp.app, ["server", "status"]).stdout)
    assert status["token"] == "per-launch"


def test_server_start_checks_the_endpoint_instead_of_spawning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    result = runner.invoke(QwenloopApp.app, ["server", "start", "--base-url", "http://h:1/v1"])
    assert result.exit_code == 0, result.output
    started = json.loads(result.stdout)
    assert (started["backend"], started["healthy"], started["pid"]) == ("openai-compat", True, None)


def test_server_start_honours_vllm_and_the_configured_timeout_and_window(
    monkeypatch: pytest.MonkeyPatch, isolated_settings: Path
) -> None:
    isolated_settings.write_text(
        "startup_timeout_seconds = 11\ncontext_window = 16384\n", encoding="utf-8"
    )
    seen: dict[str, object] = {}
    info = ServerInfo(Backend.VLLM, Profiles.NVIDIA_BF16.name, "x", True, False, 5, "t")

    class Vllm:
        async def start(self, profile):  # type: ignore[no-untyped-def]
            seen["profile"] = profile
            return info

    async def ready(_server, value, *, timeout_seconds):  # type: ignore[no-untyped-def]
        seen["timeout"] = timeout_seconds
        return value

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.VllmServer", Vllm)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._wait_until_ready", ready
    )
    result = runner.invoke(QwenloopApp.app, ["server", "start", "--backend", "vllm"])
    assert result.exit_code == 0, result.output
    assert seen["timeout"] == 11
    assert seen["profile"].name == Profiles.NVIDIA_BF16.name  # type: ignore[attr-defined]
    assert seen["profile"].context_window == 16384  # type: ignore[attr-defined]


@pytest.mark.parametrize(("idle", "expected"), [(0, None), (120, 120.0), (900, 900.0)])
def test_server_for_applies_the_idle_timeout_to_requests(idle: int, expected: float | None) -> None:
    """#345: `idle_timeout_seconds` reaches the model request; 0 waits indefinitely."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.qwen_config import QwenConfig

    config = QwenConfig(base_url="http://127.0.0.1:11434/v1", idle_timeout_seconds=idle)
    server, _ = QwenloopApp._server_for(config)
    assert server.request_timeout_seconds == expected  # type: ignore[attr-defined]


def test_with_nothing_configured_a_running_ollama_is_attached(
    no_local_ollama: FakeOllamaProbe,
) -> None:
    """#388: an unconfigured qwenloop attaches to a running local Ollama, serving this
    era's default model, instead of starting a llama.cpp server of its own."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.qwen_config import QwenConfig

    no_local_ollama.answer = True
    server, profile = QwenloopApp._server_for(QwenConfig())
    assert isinstance(server, OpenAICompatServer)
    assert server.base_url == "http://127.0.0.1:11434/v1"  # type: ignore[attr-defined]
    assert profile.name == ConfigSupport.DEFAULT_ENDPOINT_MODEL
    assert no_local_ollama.asked == 1


@pytest.mark.parametrize(
    "config",
    [
        {"backend": "llama.cpp"},
        {"base_url": "http://gpu-box:8000/v1"},
    ],
)
def test_a_configured_backend_or_endpoint_never_pays_the_probe(
    no_local_ollama: FakeOllamaProbe, config: dict[str, str]
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.backend import Backend
    from vibey.domain.qwenloop.models.qwen_config import QwenConfig

    no_local_ollama.answer = True
    loaded = QwenConfig(
        backend=Backend(config.get("backend", "auto")), base_url=config.get("base_url", "")
    )
    QwenloopApp._select(loaded)
    assert no_local_ollama.asked == 0


def test_without_a_running_ollama_the_portable_backend_is_unchanged(
    no_local_ollama: FakeOllamaProbe,
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.qwen_config import QwenConfig

    server, _ = QwenloopApp._server_for(QwenConfig())
    assert isinstance(server, LlamaCppServer)
    assert no_local_ollama.asked == 1


def _compat_server():  # type: ignore[no-untyped-def]
    from vibey.infrastructure.qwenloop.controllers.open_ai_compat_server import OpenAICompatServer

    return OpenAICompatServer("http://127.0.0.1:11434/v1", "codellama:7b")


def test_a_model_ollama_says_cannot_call_tools_gets_the_text_protocol(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    capsys: pytest.CaptureFixture[str],
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    unknown_model_capabilities.reported = frozenset({"completion"})
    server = _compat_server()
    QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO)
    assert server.text_tools is True
    assert unknown_model_capabilities.asked == [("http://127.0.0.1:11434/v1", "codellama:7b")]
    assert "codellama:7b: carrying tool calls as text" in capsys.readouterr().err


def test_a_tool_capable_or_unknown_model_stays_native_under_auto(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    for reported in (frozenset({"completion", "tools"}), None):
        unknown_model_capabilities.reported = reported
        server = _compat_server()
        QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO)
        assert server.text_tools is False


def test_auto_never_asks_a_server_that_is_not_an_attached_endpoint(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol
    from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer

    unknown_model_capabilities.reported = frozenset()
    server = LlamaCppServer(tmp_path)
    QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO)
    assert server.text_tools is False and unknown_model_capabilities.asked == []


def test_text_forces_the_protocol_and_native_forbids_it(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    capsys: pytest.CaptureFixture[str],
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    unknown_model_capabilities.reported = frozenset({"tools"})
    forced, left = _compat_server(), _compat_server()
    QwenloopApp._choose_tool_protocol(forced, ToolProtocol.TEXT)
    QwenloopApp._choose_tool_protocol(left, ToolProtocol.NATIVE)
    assert forced.text_tools is True and left.text_tools is False
    assert unknown_model_capabilities.asked == []
    assert "carrying tool calls as text" in capsys.readouterr().err


def test_a_server_the_runner_did_not_build_is_left_alone() -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    assert QwenloopApp._choose_tool_protocol(object(), ToolProtocol.TEXT) is None  # type: ignore[arg-type]


def test_a_run_on_a_model_without_tools_says_it_is_using_the_text_protocol(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    unknown_model_capabilities.reported = frozenset({"completion"})
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("QWENLOOP_MODEL", "codellama:7b")
    result = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)])
    assert "codellama:7b: carrying tool calls as text" in result.stderr


# --- the MCP session pool's lifecycle (SP-LOOPS Phase 5, R5) --------------------------------


class RecordingGateway:
    """Stands in for McpGateway: remembers how it was discovered and how often it was closed."""

    CONFIG_ENV = "QWENLOOP_MCP_CONFIG"
    made: list["RecordingGateway"] = []

    def __init__(self, how: str, **kwargs: object) -> None:
        self.how = how
        self.kwargs = kwargs
        self.closed = 0

    @classmethod
    def discover(cls, cwd: Path, **kwargs: object) -> "RecordingGateway":
        gateway = cls("discover", cwd=cwd, **kwargs)
        cls.made.append(gateway)
        return gateway

    @classmethod
    def from_document(cls, document: object, **kwargs: object) -> "RecordingGateway":
        gateway = cls("document", document=document, **kwargs)
        cls.made.append(gateway)
        return gateway

    async def aclose(self) -> None:
        self.closed += 1


@pytest.fixture
def recording_gateway(monkeypatch: pytest.MonkeyPatch) -> list[RecordingGateway]:
    RecordingGateway.made = []
    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.McpGateway", RecordingGateway)
    return RecordingGateway.made


class HealthyServer:
    """An attached server that is already up, so `_run_plan` goes straight to the run."""

    def inspect(self, _profile):  # type: ignore[no-untyped-def]
        return ServerInfo(Backend.OPENAI_COMPAT, "p", "http://127.0.0.1:1/v1", False, True)

    async def health(self, _info):  # type: ignore[no-untyped-def]
        return True


@pytest.mark.parametrize("outcome", ["completed", "failed", "wind-down", "sigterm", "raised"])
async def test_the_pool_is_closed_when_the_run_ends_however_it_ends(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    recording_gateway: list[RecordingGateway],
    outcome: str,
) -> None:
    """Whether the run completes, fails, winds down, raises, or is stopped by SIGTERM, every MCP
    server it started is closed. SIGTERM cancels the run task, so the `finally` runs; the handler
    is called directly here and no signal is sent."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.mcp_limits import McpLimits

    loop = asyncio.get_running_loop()
    handlers: dict[int, object] = {}
    removed: list[int] = []
    monkeypatch.setattr(loop, "add_signal_handler", lambda sig, cb: handlers.__setitem__(sig, cb))
    monkeypatch.setattr(loop, "remove_signal_handler", lambda sig: removed.append(sig) or True)
    statuses = {
        "completed": RunStatus.COMPLETED,
        "failed": RunStatus.FAILED,
        "wind-down": RunStatus.WINDING_DOWN,
    }

    class Runner:
        def __init__(self, _server, _store, tools, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            self.tools = tools

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            assert recording_gateway[0].closed == 0
            if outcome == "raised":
                raise RuntimeError("the model went away")
            if outcome == "sigterm":
                handlers[signal.SIGTERM]()  # type: ignore[operator]
                await asyncio.sleep(0)
            return RunState(str(kwargs["run_id"]), status=statuses[outcome], turns=1)

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", Runner)
    limits = McpLimits(request_timeout_seconds=7.0)
    task = asyncio.create_task(
        QwenloopApp._run_plan(
            HealthyServer(),  # type: ignore[arg-type]
            Profiles.PORTABLE,
            tmp_path,
            "run-1",
            "do it",
            3,
            startup_timeout_seconds=1,
            mcp_limits=limits,
        )
    )
    if outcome == "sigterm":
        with pytest.raises(asyncio.CancelledError):
            await task
    elif outcome == "raised":
        with pytest.raises(RuntimeError, match="went away"):
            await task
    else:
        assert (await task).status is statuses[outcome]
    (gateway,) = recording_gateway
    assert gateway.closed == 1
    assert gateway.kwargs["limits"] == limits
    assert gateway.kwargs["client"] == ("qwenloop", VibeyVersion.CURRENT)
    assert list(handlers) == [signal.SIGTERM] and removed == [signal.SIGTERM]


def test_a_run_stopped_by_sigterm_closes_its_servers_and_exits_130(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    recording_gateway: list[RecordingGateway],
) -> None:
    """The run task is cancelled by the SIGTERM handler; the command says so and exits 130, the
    status claudeloop reports for a stopped run, for a single run and for a storm alike."""

    class Stopped:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **_kwargs):  # type: ignore[no-untyped-def]
            raise asyncio.CancelledError

    monkeypatch.setattr("vibey.cli.qwenloop.controllers.qwenloop_app.AutonomousRunner", Stopped)
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    single = runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)])
    assert single.exit_code == 130, single.output
    assert "qwenloop stopped: SIGTERM" in single.stderr
    (tmp_path / "a" / ".git").mkdir(parents=True)
    storm = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"]
    )
    assert storm.exit_code == 130, storm.output
    assert [gateway.closed for gateway in recording_gateway] == [1, 1]


def test_the_mcp_table_reaches_every_run_and_storm_item(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
    recording_gateway: list[RecordingGateway],
) -> None:
    from vibey.domain.qwenloop.models.mcp_limits import McpLimits

    isolated_settings.write_text("[mcp]\nrestarts = 0\n", encoding="utf-8")
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("urllib.request.urlopen", FakeHttp())
    _no_managed_servers(monkeypatch)
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_issues",
        lambda _owner, _repo: None,
    )
    monkeypatch.setattr(
        "vibey.infrastructure.qwenloop.services.github.Github.list_open_pull_requests",
        lambda _owner, _repo: None,
    )
    (tmp_path / "a" / ".git").mkdir(parents=True)
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert runner.invoke(QwenloopApp.app, ["run", str(plan), "--cwd", str(tmp_path)]).exit_code == 0
    storm = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"]
    )
    assert storm.exit_code == 0, storm.output
    assert [gateway.kwargs["limits"] for gateway in recording_gateway] == [
        McpLimits(restarts=0)
    ] * 2
    assert [call["tools"]._mcp for call in recording_runner] == recording_gateway  # type: ignore[attr-defined]
    assert [gateway.closed for gateway in recording_gateway] == [1, 1]


# --- the run's capability snapshot (SP-LOOPS Phase 5, Task 8; R3, R4, R8) ---------------------

FAKE_MCP_SERVER = str(
    Path(__file__).resolve().parents[2] / "fixtures" / "qwenloop" / "fake_mcp_server.py"
)
_DONE = "```qwenloop-verdict\npass\n```\nQWENLOOP_TASK_FULLY_COMPLETE"
_WRITE = ChatChunk(tool_call={"name": "write_file", "arguments": {"path": "a", "content": "b"}})


class ScriptedModel:
    """An attached model that is already up and answers each turn from a script. Starting it is
    recorded, so a test can show a run never got that far."""

    def __init__(self, turns: list[list[ChatChunk]], *, healthy: bool = True) -> None:
        self.turns = turns
        self.healthy = healthy
        self.seen: list[list[object]] = []
        self.started = 0

    def inspect(self, _profile):  # type: ignore[no-untyped-def]
        if not self.healthy:
            return None
        return ServerInfo(Backend.OPENAI_COMPAT, "p", "http://127.0.0.1:1/v1", False, True)

    async def health(self, _info):  # type: ignore[no-untyped-def]
        return self.healthy

    async def start(self, _profile):  # type: ignore[no-untyped-def]
        self.started += 1
        raise AssertionError("the model server was started")

    async def chat_stream(self, _info, messages):  # type: ignore[no-untyped-def]
        self.seen.append(list(messages))
        for chunk in self.turns[len(self.seen) - 1]:
            yield chunk


def _snapshot_run(tmp_path: Path) -> tuple[CapabilityDocumentWriter, Path, Path]:
    """A run folder with one plugin (a skill and a command), a worktree, and a plan in it."""
    writer = CapabilityDocumentWriter(tmp_path / "conductor")
    writer.plugin("alpha", skills={"lint": "Lints the tree."}, commands={"verify": "Verifies."})
    cwd = tmp_path / "worktree"
    cwd.mkdir()
    plan = cwd / "plan.md"
    plan.write_text("do it", encoding="utf-8")
    return writer, cwd, plan


def test_a_refused_document_exits_78_before_the_server_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    writer, cwd, plan = _snapshot_run(tmp_path)
    path = writer.write()
    path.chmod(0o644)
    model = ScriptedModel([], healthy=False)
    chosen: list[object] = []
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda config: chosen.append(config) or (model, Profiles.PORTABLE),
    )
    result = runner.invoke(
        QwenloopApp.app, ["run", str(plan), "--cwd", str(cwd), "--capabilities", str(path)]
    )
    assert result.exit_code == 78, result.output
    assert (
        f"qwenloop cannot start: the capability document {path} was refused or could not be "
        "read; the run does not start without it"
    ) in result.stderr
    assert (model.started, chosen) == (0, [])
    assert not (cwd / ".qwenloop").exists()


def test_capabilities_are_for_one_plan_not_a_storm(tmp_path: Path) -> None:
    # Rich decides the colour codes, the error box and the line breaks from the terminal,
    # which differ between a developer's shell and CI. Strip the codes, the box drawing and
    # every space, then compare the words.
    result = runner.invoke(
        QwenloopApp.app, ["run", "--storm", "--capabilities", str(tmp_path / "capabilities.json")]
    )
    assert result.exit_code == 2
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "pass--capabilitieswithPLAN,notwith--storm" in re.sub(r"[\s│╭╮╰╯─]", "", plain)


def test_capabilities_applied_is_in_the_runs_events_with_counts_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    writer, cwd, plan = _snapshot_run(tmp_path)
    (cwd / "CLAUDE.md").write_text("Run the gates.\n", encoding="utf-8")
    elsewhere = Path(os.path.realpath(tmp_path)) / "elsewhere"
    server = McpServerSpec("probe", "local", (sys.executable, FAKE_MCP_SERVER), None, ())
    path = writer.write(mcp_servers=(server,), folders=(elsewhere,))
    model = ScriptedModel([[_WRITE, ChatChunk(text=_DONE)]])
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (model, Profiles.PORTABLE),
    )
    result = runner.invoke(
        QwenloopApp.app,
        ["run", str(plan), "--cwd", str(cwd), "--run-id", "r1", "--capabilities", str(path)],
    )
    assert result.exit_code == 0, result.output
    notice = CapabilityLoader.OUTSIDE_WORKTREE.format(folder=elsewhere)
    events = (cwd / ".qwenloop" / "runs" / "r1" / "events.jsonl").read_text(encoding="utf-8")
    assert json.loads(events.splitlines()[0]) == {
        "type": "capabilities.applied",
        "digest": "sha256:" + "5e" * 32,
        "plugins": 1,
        "skills": 1,
        "commands": 1,
        "mcp_servers": 1,
        "listing": "full",
        "instruction_files": ["CLAUDE.md"],
        "notices": [notice],
    }
    assert events.count("capabilities.applied") == 1
    assert "Run the gates." not in events
    assert f"qwenloop: {notice}" in result.stderr
    system = model.seen[0][0]
    assert system.content.endswith(  # type: ignore[attr-defined]
        f"{CapabilityListing.SKILLS_HEADING}\nRead one with skill_read; skills_list pages through them.\n"
        "- alpha:lint - Lints the tree.\n- alpha:verify (command)\n\n"
        f"{CapabilityListing.SERVERS_HEADING}\nCall mcp_list to see a server's tools, and mcp_call to use one.\n"
        f"- probe (local)\n\n{CapabilityLoader.CONVENTIONS}\n\n"
        f"{InstructionFiles.HEADING.format(name='CLAUDE.md')}\n\nRun the gates.\n"
    )


def test_a_snapshot_run_is_given_its_shelf_its_answer_budget_and_exactly_its_servers(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
    recording_gateway: list[RecordingGateway],
) -> None:
    """With a snapshot: the shelf, `[loops] capability_answer_tokens` within the run's own result
    cut, and the snapshot's servers alone (R4). Without one: no shelf, discovery, no block."""
    from vibey.domain.qwenloop.models.mcp_limits import McpLimits

    isolated_settings.write_text(
        "max_tool_result_chars = 5000\n[mcp]\nrestarts = 0\n", encoding="utf-8"
    )
    writer, cwd, plan = _snapshot_run(tmp_path)
    path = writer.write(capability_answer_tokens=1000)
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (ScriptedModel([]), Profiles.PORTABLE),
    )
    argv = ["run", str(plan), "--cwd", str(cwd)]
    assert runner.invoke(QwenloopApp.app, [*argv, "--capabilities", str(path)]).exit_code == 0
    assert runner.invoke(QwenloopApp.app, argv).exit_code == 0
    snapshot, plain = recording_runner
    snapshot_gateway, plain_gateway = recording_gateway
    tools = snapshot["tools"]
    assert isinstance(tools, SandboxTools)
    assert tools.answer_chars == SandboxTools.answer_budget(1000, 5000) == 4000
    assert [entry.name for entry in tools._shelf.entries] == ["alpha:lint", "alpha:verify"]  # type: ignore[union-attr]
    assert tools._mcp is snapshot_gateway  # type: ignore[attr-defined]
    assert snapshot_gateway.how == "document"
    assert snapshot_gateway.kwargs["document"].digest == "sha256:" + "5e" * 32  # type: ignore[attr-defined]
    assert snapshot_gateway.kwargs["limits"] == McpLimits(restarts=0)
    assert snapshot_gateway.kwargs["environ"] is os.environ
    assert str(snapshot["capabilities"]).startswith(CapabilityListing.SKILLS_HEADING)
    assert [event["type"] for event in snapshot["opening_events"]] == ["capabilities.applied"]  # type: ignore[attr-defined]
    plain_tools = plain["tools"]
    assert isinstance(plain_tools, SandboxTools)
    assert plain_tools._shelf is None  # type: ignore[attr-defined]
    assert plain_tools.answer_chars == SandboxTools.answer_budget(
        BundleSpec.DEFAULT_CAPABILITY_ANSWER_TOKENS, 5000
    )
    assert (plain_gateway.how, plain["capabilities"], plain["opening_events"]) == (
        "discover",
        "",
        (),
    )
    assert [gateway.closed for gateway in recording_gateway] == [1, 1]


def test_no_env_value_reaches_argv_events_or_logs(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    isolated_settings: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """A value the snapshot lets one server keep (`env_allow`) reaches that server and nothing
    else: not its command line, not the run's events or folder, not a log line, not stderr."""
    caplog.set_level(logging.DEBUG)
    sentinel = "t8-sentinel-value-that-must-never-be-written"
    monkeypatch.setenv("QWEN_T8_PROBE", sentinel)
    isolated_settings.write_text("[mcp]\nclose_grace_seconds = 0\n", encoding="utf-8")
    writer, cwd, plan = _snapshot_run(tmp_path)
    server = McpServerSpec(
        "probe", "local", (sys.executable, FAKE_MCP_SERVER), None, ("QWEN_T8_PROBE",)
    )
    path = writer.write(mcp_servers=(server,))

    def call(tool: str) -> list[ChatChunk]:
        arguments = {"server": "probe", "tool": tool, "arguments": {}}
        return [ChatChunk(tool_call={"name": "mcp_call", "arguments": arguments})]

    model = ScriptedModel([call("env-names"), call("argv"), [ChatChunk(text=_DONE)]])
    monkeypatch.setattr(
        "vibey.cli.qwenloop.controllers.qwenloop_app.QwenloopApp._server_for",
        lambda _config: (model, Profiles.PORTABLE),
    )
    result = runner.invoke(
        QwenloopApp.app,
        ["run", str(plan), "--cwd", str(cwd), "--run-id", "r2", "--capabilities", str(path)],
    )
    assert result.exit_code == 0, result.output
    run_dir = cwd / ".qwenloop" / "runs" / "r2"
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "QWEN_T8_PROBE" in events  # the server was given the name, so it held the value
    assert "fake_mcp_server.py" in events  # and its command line was recorded
    written = [file.read_text(encoding="utf-8") for file in run_dir.rglob("*") if file.is_file()]
    captured = capfd.readouterr()
    for text in (*written, caplog.text, result.stdout, result.stderr, captured.out, captured.err):
        assert sentinel not in text


def test_run_plan_passes_the_shell_timeout(tmp_path: Path) -> None:
    sleeper = [sys.executable, "-c", "import time; time.sleep(5)"]
    server = ScriptedInferenceServer(
        [
            [ChatChunk(tool_call={"name": "shell", "arguments": {"argv": sleeper}})],
            [ChatChunk(text="stopping here")],
        ]
    )
    started = time.monotonic()
    asyncio.run(
        QwenloopApp._run_plan(
            server,
            Profiles.PORTABLE,
            tmp_path,
            "shell-timeout",
            "plan",
            2,
            startup_timeout_seconds=1,
            shell_timeout_seconds=0.5,
        )
    )
    assert time.monotonic() - started < 4
    assert any("command timed out" in message.content for message in server.seen[1])


def test_run_plan_shell_timeout_is_keyword_only_with_the_old_default() -> None:
    parameter = inspect.signature(QwenloopApp._run_plan).parameters["shell_timeout_seconds"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default == 120.0
