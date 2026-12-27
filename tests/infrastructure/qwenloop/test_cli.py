# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import functools
import inspect
import io
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from tests.fakes.qwenloop import ScriptedGithub, ScriptedInferenceServer
from tests.infrastructure.qwenloop.fakes import (
    CapabilityDocumentWriter,
    FakeOllamaModelProbe,
    FakeOllamaProbe,
)
from vibey.capabilities.runners.models.instruction_files import InstructionFiles
from vibey.capabilities.runners.models.mcp_server_spec import McpServerSpec
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.capabilities.runners.services.capability_listing import CapabilityListing
from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.cli.qwenloop.services.interfaces.qwenloop_composition_interface import (
    QwenloopCompositionInterface,
)
from vibey.cli.qwenloop.services.qwenloop_composition import QwenloopComposition
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.model_profile import ModelProfile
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
from vibey.infrastructure.qwenloop.repositories.model_cache import ModelCache
from vibey.infrastructure.qwenloop.services.capability_loader import CapabilityLoader
from vibey.infrastructure.qwenloop.services.sandbox_tools import SandboxTools

runner = CliRunner()


def machine(**fields: object) -> QwenloopComposition:
    """The test's machine: no tool installed, no local Ollama and no model facts unless the
    test says otherwise, so no invocation reaches the developer's own services."""
    fields.setdefault("which", lambda _name: None)
    fields.setdefault("ollama_probe", FakeOllamaProbe(available=False))
    fields.setdefault("model_probe", FakeOllamaModelProbe())
    return QwenloopComposition(**fields)  # type: ignore[arg-type]


def invoke(argv: list[str], **fields: object) -> Result:
    return runner.invoke(QwenloopApp.app, argv, obj=machine(**fields))


def endpoint(http: object) -> Callable[..., OpenAICompatServer]:
    """The openai-compat server over an in-memory endpoint."""
    return functools.partial(OpenAICompatServer, opener=http)


def test_server_benchmark_persists_measured_default(tmp_path: Path) -> None:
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

    response = invoke(
        ["server", "benchmark"],
        benchmark=Benchmark,
        llama_server=Server,
        cache_path=lambda _name: tmp_path,
    )
    assert response.exit_code == 0
    assert '"winner": "hybrid"' in response.stdout
    assert (tmp_path / "dispatch-benchmark.json").read_text(encoding="utf-8") == "hybrid"


def test_server_benchmark_starts_unhealthy_server(tmp_path: Path) -> None:
    initial = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, False)
    ready = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, True)

    class Server:
        started = False

        def inspect(self, _profile: object) -> ServerInfo:
            return initial

        async def health(self, _info: ServerInfo) -> bool:
            return self.started

        async def start(self, _profile: object) -> ServerInfo:
            self.started = True
            return ready

    class Benchmark:
        async def run(self, *_args: object, **_kwargs: object) -> DispatchBenchmarkResult:
            return DispatchBenchmarkResult("direct", 2.0, 1.0, None, 1, 1)

        @staticmethod
        def save(_value: DispatchBenchmarkResult, _path: Path) -> None:
            return None

    assert (
        invoke(
            ["server", "benchmark"],
            benchmark=Benchmark,
            llama_server=Server,
            cache_path=lambda _name: tmp_path,
        ).exit_code
        == 0
    )


def test_server_benchmark_reports_runtime_failure() -> None:
    class Benchmark:
        async def run(self, *_args: object, **_kwargs: object) -> DispatchBenchmarkResult:
            raise RuntimeError("model unavailable")

    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, True)

    class Server:
        def inspect(self, _profile: object) -> ServerInfo:
            return info

        async def health(self, _info: ServerInfo) -> bool:
            return True

    response = invoke(["server", "benchmark"], benchmark=Benchmark, llama_server=Server)
    assert response.exit_code == 1
    assert "benchmark unavailable" in response.stderr


def test_version() -> None:
    """Asserts the CLI reports the package's own version, not a literal.

    Hardcoding it meant every release broke this test: the bump moves
    pyproject.toml and __init__.py, the literal stays behind, and CI fails on
    `assert "0.1.0" in "qwenloop 0.2.0"` — a failure that says nothing about the
    CLI and everything about the test.
    """
    result = invoke(["--version"])
    assert result.exit_code == 0
    assert VibeyVersion.CURRENT in result.stdout


def test_union_commands_are_present() -> None:
    result = invoke(["--help"])
    assert result.exit_code == 0
    for command in ("run", "resume", "doctor", "cloud", "api", "voice", "model", "server"):
        assert command in result.stdout


def test_model_list_does_not_download() -> None:
    listed = invoke(["model", "list"])
    assert listed.exit_code == 0
    assert "Q5_K_M" in listed.stdout


def test_local_equivalent() -> None:
    result = invoke(["cloud"])
    assert result.exit_code == 0
    assert "local qwenloop equivalent" in result.stdout


def test_identity_usage_and_controls(tmp_path: Path) -> None:
    assert invoke(["whoami"]).exit_code == 0
    assert invoke(["usage", "--cwd", str(tmp_path)]).exit_code == 0
    run_id = "abc"
    assert invoke(["stop", run_id, "--cwd", str(tmp_path)]).exit_code == 0
    assert invoke(["wind-down", run_id, "--cwd", str(tmp_path)]).exit_code == 0
    assert invoke(["prompt", run_id, "hello", "--cwd", str(tmp_path)]).exit_code == 0
    inbox = tmp_path / ".qwenloop" / "runs" / run_id / "control" / "inbox"
    assert len(list(inbox.glob("*.json"))) == 3


def test_controls_are_named_by_the_time_they_were_sent(tmp_path: Path) -> None:
    ticks = iter(range(1_000, 1_003))
    for arguments in (["prompt", "abc", "first"], ["stop", "abc"], ["prompt", "abc", "second"]):
        sent = invoke([*arguments, "--cwd", str(tmp_path)], time_ns=lambda: next(ticks))
        assert sent.exit_code == 0
    inbox = tmp_path / ".qwenloop" / "runs" / "abc" / "control" / "inbox"
    files = sorted(inbox.glob("*.json"))
    assert [path.name[:20] for path in files] == [f"{tick:020d}" for tick in range(1_000, 1_003)]
    assert [json.loads(path.read_text(encoding="utf-8")) for path in files] == [
        {"type": "prompt", "text": "first"},
        {"type": "stop"},
        {"type": "prompt", "text": "second"},
    ]


def test_model_inspection_validation_and_remove(tmp_path: Path) -> None:
    assert invoke(["model", "inspect"]).exit_code == 0
    empty = ModelCache(tmp_path)
    assert invoke(["model", "verify"], model_cache=lambda: empty).exit_code != 0
    assert invoke(["model", "remove", "portable"]).exit_code != 0
    assert invoke(["model", "remove", "portable", "--yes"]).exit_code == 0
    bf16 = invoke(["model", "install", "--profile", "nvidia-bf16"])
    assert bf16.exit_code == 0
    assert "BF16" in bf16.stdout


def test_server_and_tool_commands() -> None:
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

    assert invoke(["server", "status"], llama_server=Server, vllm_server=Server).exit_code == 0
    assert invoke(["server", "start"], llama_server=Server, vllm_server=Server).exit_code == 0
    assert invoke(["server", "stop"], llama_server=Server, vllm_server=Server).exit_code == 0
    assert (
        invoke(["tool", "approve", "read_file"], llama_server=Server, vllm_server=Server).exit_code
        == 0
    )
    assert invoke(["tool", "deny", "shell"], llama_server=Server, vllm_server=Server).exit_code == 0


def test_doctor_paths() -> None:
    assert invoke(["doctor"]).exit_code == 1
    assert invoke(["doctor"], which=lambda _name: "/bin/tool").exit_code == 0


@pytest.mark.parametrize(
    ("status", "expected"),
    [(RunStatus.COMPLETED, 0), (RunStatus.WINDING_DOWN, 75), (RunStatus.FAILED, 1)],
)
def test_run_statuses(tmp_path: Path, status: RunStatus, expected: int) -> None:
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

    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path)], llama_server=Server, runner_factory=FakeRunner
    )
    assert result.exit_code == expected


def test_run_start_and_unavailable(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("missing")

    result = invoke(["run", str(plan), "--cwd", str(tmp_path)], llama_server=Server)
    assert result.exit_code == 1
    assert "unavailable" in result.stderr


@pytest.mark.parametrize("flag", ["--desktop-notifications", "--no-desktop-notifications"])
def test_run_still_accepts_the_retired_desktop_notifications_flag(
    tmp_path: Path, flag: str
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

    result = invoke(["run", str(plan), "--cwd", str(tmp_path), flag], llama_server=Server)
    assert result.exit_code == 1, result.output
    assert "unavailable" in result.stderr


def test_run_waits_for_new_server(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, False, 1)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            return info

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **_kwargs):  # type: ignore[no-untyped-def]
            return RunState("run", status=RunStatus.COMPLETED)

    assert (
        invoke(
            ["run", str(plan), "--cwd", str(tmp_path)],
            llama_server=Server,
            runner_factory=FakeRunner,
        ).exit_code
        == 0
    )


def test_server_start_reports_unavailable() -> None:
    class Server:
        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("missing runtime")

    result = invoke(["server", "start", "--backend", "llama.cpp"], llama_server=Server)
    assert result.exit_code == 1
    assert "unavailable" in result.stderr


def test_turn_worker_requires_explicit_rabbitmq_mode() -> None:
    result = invoke(["server", "turn-worker"])
    assert result.exit_code == 2
    assert "requires turn_dispatch_mode" in result.stderr


RABBITMQ = 'turn_dispatch_mode = "rabbitmq"\nturn_queue_url = "amqp://broker"\n'


def test_turn_worker_hosts_a_healthy_server(isolated_settings: Path) -> None:
    isolated_settings.write_text(RABBITMQ, encoding="utf-8")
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

    result = invoke(["server", "turn-worker"], turn_worker=Worker, llama_server=Server)
    assert result.exit_code == 0
    assert Worker.seen == ("amqp://broker", info)


def test_turn_worker_starts_server_and_reports_worker_failure(isolated_settings: Path) -> None:
    isolated_settings.write_text(RABBITMQ, encoding="utf-8")
    info = ServerInfo(Backend.OPENAI_COMPAT, "local", "url", False, False)

    class Server:
        started = False

        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return self.started

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            self.started = True
            return info

    class Worker:
        def __init__(self, _url: str, *, request_queue: str) -> None:
            pass

        async def serve(self, _server, _info):  # type: ignore[no-untyped-def]
            raise RuntimeError("broker unavailable")

    result = invoke(["server", "turn-worker"], turn_worker=Worker, llama_server=Server)
    assert result.exit_code == 1
    assert "turn worker unavailable" in result.stderr


def test_server_stop_when_nothing_is_running() -> None:
    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

    result = invoke(["server", "stop"], llama_server=Server, vllm_server=Server)
    assert result.exit_code == 0
    assert "not running" in result.stdout


def test_wait_until_ready_paths() -> None:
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

    with pytest.raises(RuntimeError, match="exited"):
        asyncio.run(
            QwenloopApp._wait_until_ready(
                Unhealthy(), dead, timeout_seconds=1, composition=machine(kill=missing)
            )
        )


def _cache_that(install: Callable[..., Path]) -> Callable[[], ModelCache]:
    """A model cache whose install is the test's."""

    class Cache(ModelCache):
        def install(self, profile: ModelProfile) -> Path:
            return install(profile)

    return Cache


def test_portable_install_is_explicit(tmp_path: Path) -> None:
    target = tmp_path / "model.gguf"
    result = invoke(
        ["model", "install", "--profile", "portable"],
        model_cache=_cache_that(lambda _profile: target),
    )
    assert result.exit_code == 0
    assert str(target) in result.stdout


def test_portable_install_reports_error() -> None:
    def fail(_profile: ModelProfile) -> Path:
        raise ValueError("bad artifact")

    result = invoke(["model", "install", "--profile", "portable"], model_cache=_cache_that(fail))
    assert result.exit_code != 0


def test_remove_existing_profile_is_recoverable(tmp_path: Path) -> None:
    target = tmp_path / "models" / "portable"
    target.mkdir(parents=True)
    result = invoke(["model", "remove", "portable", "--yes"], cache_path=lambda _name: tmp_path)
    assert result.exit_code != 0
    assert "Trash" in result.output


def test_entry_helpers(capsys: pytest.CaptureFixture[str]) -> None:
    """Each console script runs the one command line as its own engine (ADR-0064)."""
    for entry, name in ((QwenloopApp.gptoss_main, "gptossloop"), (QwenloopApp.main, "qwenloop")):
        with pytest.raises(SystemExit) as stopped:
            entry(["--version"])
        assert stopped.value.code == 0
        assert capsys.readouterr().out == f"{name} {VibeyVersion.CURRENT}\n"


def test_composition_defaults_to_production() -> None:
    composition = QwenloopComposition()
    assert composition.llama_server is LlamaCppServer
    assert composition.compat_server is OpenAICompatServer
    assert composition.which is shutil.which
    assert composition.identity is None
    assert isinstance(composition, QwenloopCompositionInterface)


def test_composition_is_found_in_the_context_and_released_after() -> None:
    result = invoke(["cloud"], identity=ConfigSupport.gptossloop())
    assert "local gptossloop equivalent" in result.stdout
    assert "local qwenloop equivalent" in runner.invoke(QwenloopApp.app, ["cloud"]).stdout


def _machine(*, which: str | None = "/usr/bin/nvidia-smi", run=None) -> QwenloopComposition:
    """A Linux machine whose tool lookup and process run are the test's."""
    answer = subprocess.CompletedProcess([], 0, "40960\n2048\n", "")
    return machine(
        which=lambda _name: which,
        system=lambda: "Linux",
        run=run or (lambda *_args, **_kwargs: answer),
    )


def test_nvidia_vram_probe() -> None:
    assert QwenloopApp._nvidia_vram(_machine()) == 40960 * 1024 * 1024


def test_nvidia_vram_probe_off_linux() -> None:
    assert QwenloopApp._nvidia_vram(machine(system=lambda: "Darwin")) == 0


def test_nvidia_vram_probe_without_driver() -> None:
    assert QwenloopApp._nvidia_vram(_machine(which=None)) == 0


@pytest.mark.parametrize("failure", [OSError("missing"), ValueError("bad")])
def test_nvidia_vram_probe_failure(failure: Exception) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise failure

    assert QwenloopApp._nvidia_vram(_machine(run=fail)) == 0


def test_run_rejects_storm_with_plan(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = invoke(["run", str(plan), "--storm"])
    assert result.exit_code != 0
    assert "not both" in result.output


def test_run_requires_plan_when_not_storm() -> None:
    result = invoke(["run"])
    assert result.exit_code != 0
    assert "PLAN is required" in result.output


def test_discover_storm_repos_filters_uncloned_and_handles_gh_failure(
    tmp_path: Path,
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b").mkdir()  # not cloned: no .git
    listed = machine(github=ScriptedGithub(names=["a", "b", "c"]))
    assert QwenloopApp._discover_storm_repos("owner", tmp_path, listed) == ["a"]
    failed = machine(github=ScriptedGithub(names=None))
    assert QwenloopApp._discover_storm_repos("owner", tmp_path, failed) == []


def test_storm_sweep_reports_per_repo_status_and_tally(tmp_path: Path) -> None:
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

    result = invoke(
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
        llama_server=Server,
        runner_factory=FakeRunner,
        github=ScriptedGithub(names=["a", "b"], issues=None, pull_requests=None),
    )
    assert result.exit_code == 0
    assert "a\tcompleted\t3" in result.stdout
    assert "b\tfailed\t3" in result.stdout
    assert "qwenstorm complete: 1/2 repos completed" in result.stdout


def _git_answers(stdout: str, *, code: int = 0, stderr: str = "") -> QwenloopComposition:
    result = subprocess.CompletedProcess([], code, stdout, stderr)
    return _machine(which="/usr/bin/git", run=lambda *_args, **_kwargs: result)


def test_tracked_repository_context_names_the_real_stack() -> None:
    machine = _git_answers("pyproject.toml\0src/app.py\0tests/test_app.py\0")
    context = QwenloopApp._tracked_repository_context(Path("/repo"), machine)
    assert "pyproject.toml" in context
    assert "no tracked Go manifest" in context
    assert "Python is part" in context


def test_tracked_repository_context_preserves_a_tracked_go_stack() -> None:
    machine = _git_answers("go.mod\0internal/main.go\0")
    context = QwenloopApp._tracked_repository_context(Path("/repo"), machine)
    assert "go.mod" in context
    assert "no tracked Go manifest" not in context
    assert "Python is part" not in context


@pytest.mark.parametrize(("code", "stderr"), [(1, "not a repository"), (0, "")])
def test_tracked_repository_context_handles_missing_facts(code: int, stderr: str) -> None:
    machine = _git_answers("", code=code, stderr=stderr)
    context = QwenloopApp._tracked_repository_context(Path("/repo"), machine)
    assert "inspect the repository" in context or "no tracked files" in context


def test_tracked_repository_context_handles_probe_error() -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError("git missing")

    machine = _machine(which="/usr/bin/git", run=fail)
    assert "probe unavailable" in QwenloopApp._tracked_repository_context(Path("/repo"), machine)


def test_tracked_repository_context_handles_missing_git() -> None:
    context = QwenloopApp._tracked_repository_context(Path("/repo"), _machine(which=None))
    assert "git is not installed" in context


def test_storm_retries_a_failed_item_until_it_converges(tmp_path: Path) -> None:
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

    result = invoke(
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
        llama_server=Server,
        runner_factory=FakeRunner,
        github=ScriptedGithub(issues=[RepoItem(1, "fix", "")], pull_requests=[]),
    )
    assert result.exit_code == 0, result.output
    assert calls == 2
    assert "a issue#1\tattempt 1/2\tfailed\t2" in result.stdout
    assert "a issue#1\tcompleted\t2 (attempt 2/2)" in result.stdout
    assert "qwenstorm complete: 1/1 repos completed (1/1 items completed)" in result.stdout


def test_storm_reports_failed_turns_for_the_current_item(tmp_path: Path) -> None:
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

    result = invoke(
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
        llama_server=Server,
        runner_factory=FakeRunner,
        github=ScriptedGithub(
            issues=[RepoItem(1, "first", ""), RepoItem(2, "second", "")], pull_requests=[]
        ),
    )
    assert result.exit_code == 0, result.output
    assert "a issue#2\tfailed\t5" in result.stdout
    assert "a issue#2\tfailed\t9" not in result.stdout
    assert "a\tfailed\t9" in result.stdout


def test_storm_reports_a_successful_empty_backlog_without_starting_a_run(tmp_path: Path) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    result = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"],
        llama_server=Server,
        github=ScriptedGithub(issues=[], pull_requests=[]),
    )
    assert result.exit_code == 0
    assert "a\tno-open-items\t0" in result.stdout
    assert "qwenstorm complete: 1/1 repos completed (0/0 items completed)" in result.stdout


def test_storm_skips_repo_not_cloned_locally(tmp_path: Path) -> None:
    result = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "missing"],
        github=ScriptedGithub(names=[]),
    )
    assert result.exit_code == 0
    assert "skip missing: not cloned" in result.stdout
    assert "qwenstorm complete: 0/0 repos completed" in result.stdout


def test_storm_continues_past_unavailable_repo(tmp_path: Path) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b" / ".git").mkdir(parents=True)

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return None

        async def start(self, _profile):  # type: ignore[no-untyped-def]
            raise OSError("no runtime")

    result = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--repo", "b"],
        llama_server=Server,
        github=ScriptedGithub(issues=None, pull_requests=None),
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
def recording_runner() -> list[dict[str, object]]:
    RecordingRunner.calls = []
    return RecordingRunner.calls


class Forbidden:
    def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise AssertionError("an endpoint run must never build a managed server")


NO_MANAGED_SERVERS = {"llama_server": Forbidden, "vllm_server": Forbidden}


def test_run_attaches_to_the_endpoint_named_by_flag(
    tmp_path: Path, recording_runner: list[dict[str, object]]
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    http = FakeHttp()
    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path), "--base-url", "http://127.0.0.1:11434/v1"],
        compat_server=endpoint(http),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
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
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    http = FakeHttp()
    empty = tmp_path / "gptossloop.toml"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("GPTOSSLOOP_CONFIG", str(empty))
    monkeypatch.delenv("GPTOSSLOOP_MODEL", raising=False)
    monkeypatch.setenv("GPTOSSLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("QWENLOOP_MODEL", "qwen3:14b")
    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path)],
        compat_server=endpoint(http),
        identity=ConfigSupport.gptossloop(),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
    )
    assert result.exit_code == 0, result.output
    info = recording_runner[0]["server_info"]
    assert isinstance(info, ServerInfo)
    assert (info.backend, info.model) == (
        Backend.OPENAI_COMPAT,
        ConfigSupport.DEFAULT_ENDPOINT_MODEL,
    )
    version = invoke(
        ["--version"],
        compat_server=endpoint(http),
        identity=ConfigSupport.gptossloop(),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
    )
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
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert (
        invoke(
            ["run", str(plan), "--cwd", str(tmp_path)],
            compat_server=endpoint(FakeHttp()),
            **NO_MANAGED_SERVERS,
            runner_factory=RecordingRunner,
        ).exit_code
        == 0
    )
    call = recording_runner[0]
    assert call["max_turns"] == 7
    profile = call["profile"]
    assert profile.context_window == 8192  # type: ignore[attr-defined]
    assert profile.repository == "http://gpu-box:11434/v1"  # type: ignore[attr-defined]


def test_run_flag_beats_config_for_max_turns(
    tmp_path: Path,
    isolated_settings: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    isolated_settings.write_text("max_turns = 7\n", encoding="utf-8")
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = invoke(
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
        compat_server=endpoint(FakeHttp()),
        runner_factory=RecordingRunner,
    )
    assert result.exit_code == 0, result.output
    assert recording_runner[0]["max_turns"] == 96


def test_extreme_effort_uses_finite_ultra_budget_when_unconfigured(
    tmp_path: Path,
    recording_runner: list[dict[str, object]],
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("stabilize it")
    result = invoke(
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
        compat_server=endpoint(FakeHttp()),
        runner_factory=RecordingRunner,
    )
    assert result.exit_code == 0, result.output
    assert recording_runner[0]["max_turns"] == 120


def test_run_hands_the_declared_empty_reply_bound_to_the_runner(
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
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path), "--backend", "openai-compat"],
        compat_server=endpoint(FakeHttp()),
        runner_factory=RecordingRunner,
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
    result = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--effort", "extreme"],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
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


def test_run_fails_loudly_when_the_endpoint_lacks_the_model(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path), "--base-url", "http://h:1/v1"],
        compat_server=endpoint(FakeHttp(b'{"data": [{"id": "llama3:8b"}]}')),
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
    result = invoke(["run", str(plan)])
    assert result.exit_code == 2
    assert "qwenloop configuration" in result.output
    assert "base_url must be an http" in result.output


def test_storm_sweeps_through_the_same_endpoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, recording_runner: list[dict[str, object]]
) -> None:
    (tmp_path / "a" / ".git").mkdir(parents=True)
    (tmp_path / "b" / ".git").mkdir(parents=True)
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    result = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a", "--repo", "b"],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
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
    (tmp_path / "a" / ".git").mkdir(parents=True)
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert (
        invoke(
            ["run", str(plan), "--cwd", str(tmp_path)],
            compat_server=endpoint(FakeHttp()),
            github=ScriptedGithub(issues=None, pull_requests=None),
            **NO_MANAGED_SERVERS,
            runner_factory=RecordingRunner,
        ).exit_code
        == 0
    )
    storm = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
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
    # `machine` installs no llama-server and no vllm
    result = invoke(["doctor"], compat_server=endpoint(FakeHttp()))
    assert result.exit_code == 0, result.output
    assert "backend: openai-compat (an OpenAI-compatible endpoint is configured)" in result.stdout
    assert "endpoint: http://127.0.0.1:11434/v1" in result.stdout
    assert "model: qwen3:14b ok" in result.stdout


def test_doctor_fails_loudly_when_the_endpoint_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    result = invoke(
        ["doctor", "--backend", "openai-compat"],
        which=lambda _name: "/bin/tool",  # binaries do not rescue it
        compat_server=endpoint(FakeHttp(urllib.error.URLError("Connection refused"))),
    )
    assert result.exit_code == 1
    assert "endpoint: http://127.0.0.1:11434/v1" in result.stdout
    assert "model: qwen3:14b unavailable" in result.stdout
    assert "qwenloop doctor: openai-compat endpoint" in result.stderr
    assert "is unreachable (Connection refused)" in result.stderr


def test_doctor_fails_loudly_when_the_model_is_missing() -> None:
    result = invoke(
        ["doctor", "--base-url", "http://h:1/v1", "--model", "qwen2.5-coder:32b"],
        compat_server=endpoint(FakeHttp()),
    )
    assert result.exit_code == 1
    assert "'qwen2.5-coder:32b' is not served by http://h:1/v1" in result.stderr


def test_server_status_reports_the_endpoint_without_its_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QWENLOOP_API_KEY", "sk-very-secret")
    argv = ["server", "status", "--base-url", "http://h:1/v1"]
    result = invoke(argv, compat_server=endpoint(FakeHttp()))
    assert result.exit_code == 0
    status = json.loads(result.stdout)
    assert status["backend"] == "openai-compat"
    assert status["healthy"] is True
    assert status["owned"] is False
    assert status["token"] == "<redacted>"
    assert "sk-very-secret" not in result.stdout

    refused = endpoint(FakeHttp(urllib.error.URLError("down")))
    down = json.loads(invoke(argv, compat_server=refused).stdout)
    assert down["healthy"] is False


def test_server_status_shows_a_managed_servers_own_token() -> None:
    info = ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", True, True, 1, "per-launch")

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return info

    status = json.loads(invoke(["server", "status"], llama_server=Server).stdout)
    assert status["token"] == "per-launch"


def test_server_start_checks_the_endpoint_instead_of_spawning() -> None:
    result = invoke(
        ["server", "start", "--base-url", "http://h:1/v1"],
        compat_server=endpoint(FakeHttp()),
        **NO_MANAGED_SERVERS,
    )
    assert result.exit_code == 0, result.output
    started = json.loads(result.stdout)
    assert (started["backend"], started["healthy"], started["pid"]) == ("openai-compat", True, None)


def test_server_start_honours_vllm_and_the_configured_timeout_and_window(
    isolated_settings: Path,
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

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    result = invoke(["server", "start", "--backend", "vllm"], vllm_server=Vllm)
    assert result.exit_code == 0, result.output
    assert seen["profile"].name == Profiles.NVIDIA_BF16.name  # type: ignore[attr-defined]
    assert seen["profile"].context_window == 16384  # type: ignore[attr-defined]


@pytest.mark.parametrize(("idle", "expected"), [(0, None), (120, 120.0), (900, 900.0)])
def test_server_for_applies_the_idle_timeout_to_requests(idle: int, expected: float | None) -> None:
    """#345: `idle_timeout_seconds` reaches the model request; 0 waits indefinitely."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    config = QwenConfig(base_url="http://127.0.0.1:11434/v1", idle_timeout_seconds=idle)
    server, _ = QwenloopApp._server_for(config, machine())
    assert server.request_timeout_seconds == expected  # type: ignore[attr-defined]


def test_with_nothing_configured_a_running_ollama_is_attached(
    no_local_ollama: FakeOllamaProbe,
) -> None:
    """#388: an unconfigured qwenloop attaches to a running local Ollama, serving this
    era's default model, instead of starting a llama.cpp server of its own."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    no_local_ollama.answer = True
    server, profile = QwenloopApp._server_for(QwenConfig(), machine(ollama_probe=no_local_ollama))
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

    no_local_ollama.answer = True
    loaded = QwenConfig(
        backend=Backend(config.get("backend", "auto")), base_url=config.get("base_url", "")
    )
    QwenloopApp._select(loaded, machine(ollama_probe=no_local_ollama))
    assert no_local_ollama.asked == 0


def test_without_a_running_ollama_the_portable_backend_is_unchanged(
    no_local_ollama: FakeOllamaProbe,
) -> None:
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp

    server, _ = QwenloopApp._server_for(QwenConfig(), machine(ollama_probe=no_local_ollama))
    assert isinstance(server, LlamaCppServer)
    assert no_local_ollama.asked == 1


def _compat_server():  # type: ignore[no-untyped-def]
    from vibey.infrastructure.qwenloop.controllers.open_ai_compat_server import OpenAICompatServer

    return OpenAICompatServer("http://127.0.0.1:11434/v1", "codellama:7b")


def test_a_model_ollama_says_cannot_call_tools_gets_the_text_protocol(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    capsys: pytest.CaptureFixture[str],
) -> None:
    facts = machine(model_probe=unknown_model_capabilities)
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    unknown_model_capabilities.reported = frozenset({"completion"})
    server = _compat_server()
    QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO, facts)
    assert server.text_tools is True
    assert unknown_model_capabilities.asked == [("http://127.0.0.1:11434/v1", "codellama:7b")]
    assert "codellama:7b: carrying tool calls as text" in capsys.readouterr().err


def test_a_tool_capable_or_unknown_model_stays_native_under_auto(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
) -> None:
    facts = machine(model_probe=unknown_model_capabilities)
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    for reported in (frozenset({"completion", "tools"}), None):
        unknown_model_capabilities.reported = reported
        server = _compat_server()
        QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO, facts)
        assert server.text_tools is False


def test_auto_never_asks_a_server_that_is_not_an_attached_endpoint(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    facts = machine(model_probe=unknown_model_capabilities)
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol
    from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer

    unknown_model_capabilities.reported = frozenset()
    server = LlamaCppServer(tmp_path)
    QwenloopApp._choose_tool_protocol(server, ToolProtocol.AUTO, facts)
    assert server.text_tools is False and unknown_model_capabilities.asked == []


def test_text_forces_the_protocol_and_native_forbids_it(
    unknown_model_capabilities,  # type: ignore[no-untyped-def]
    capsys: pytest.CaptureFixture[str],
) -> None:
    facts = machine(model_probe=unknown_model_capabilities)
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol

    unknown_model_capabilities.reported = frozenset({"tools"})
    forced, left = _compat_server(), _compat_server()
    QwenloopApp._choose_tool_protocol(forced, ToolProtocol.TEXT, facts)
    QwenloopApp._choose_tool_protocol(left, ToolProtocol.NATIVE, facts)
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
    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path)], model_probe=unknown_model_capabilities
    )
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
def recording_gateway() -> list[RecordingGateway]:
    RecordingGateway.made = []
    return RecordingGateway.made


class HealthyServer:
    """An attached server that is already up, so `_run_plan` goes straight to the run."""

    def inspect(self, _profile):  # type: ignore[no-untyped-def]
        return ServerInfo(Backend.OPENAI_COMPAT, "p", "http://127.0.0.1:1/v1", False, True)

    async def health(self, _info):  # type: ignore[no-untyped-def]
        return True


@pytest.mark.parametrize("outcome", ["completed", "failed", "wind-down", "sigterm", "raised"])
async def test_the_pool_is_closed_when_the_run_ends_however_it_ends(
    tmp_path: Path,
    recording_gateway: list[RecordingGateway],
    outcome: str,
) -> None:
    """Whether the run completes, fails, winds down, raises, or is stopped by SIGTERM, every MCP
    server it started is closed. SIGTERM cancels the run task, so the `finally` runs; the handler
    is called directly here and no signal is sent."""
    from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
    from vibey.domain.qwenloop.models.mcp_limits import McpLimits

    previous = signal.getsignal(signal.SIGTERM)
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
                # The run installed its own handler, so raising reaches the loop, not pytest.
                assert signal.getsignal(signal.SIGTERM) not in (previous, signal.SIG_DFL)
                signal.raise_signal(signal.SIGTERM)
                await asyncio.Event().wait()  # until the cancellation arrives
            return RunState(str(kwargs["run_id"]), status=statuses[outcome], turns=1)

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
            composition=machine(runner_factory=Runner, gateway=RecordingGateway),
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
    assert signal.getsignal(signal.SIGTERM) == (signal.SIG_DFL if previous is None else previous)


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

    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:11434/v1")
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    single = invoke(
        ["run", str(plan), "--cwd", str(tmp_path)],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        runner_factory=Stopped,
        **NO_MANAGED_SERVERS,
        gateway=RecordingGateway,
    )
    assert single.exit_code == 130, single.output
    assert "qwenloop stopped: SIGTERM" in single.stderr
    (tmp_path / "a" / ".git").mkdir(parents=True)
    storm = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        runner_factory=Stopped,
        **NO_MANAGED_SERVERS,
        gateway=RecordingGateway,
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
    (tmp_path / "a" / ".git").mkdir(parents=True)
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    assert (
        invoke(
            ["run", str(plan), "--cwd", str(tmp_path)],
            compat_server=endpoint(FakeHttp()),
            github=ScriptedGithub(issues=None, pull_requests=None),
            **NO_MANAGED_SERVERS,
            runner_factory=RecordingRunner,
            gateway=RecordingGateway,
        ).exit_code
        == 0
    )
    storm = invoke(
        ["run", "--storm", "--repos-root", str(tmp_path), "--repo", "a"],
        compat_server=endpoint(FakeHttp()),
        github=ScriptedGithub(issues=None, pull_requests=None),
        **NO_MANAGED_SERVERS,
        runner_factory=RecordingRunner,
        gateway=RecordingGateway,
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


def test_a_refused_document_exits_78_before_the_server_starts(tmp_path: Path) -> None:
    writer, cwd, plan = _snapshot_run(tmp_path)
    path = writer.write()
    path.chmod(0o644)
    model = ScriptedModel([], healthy=False)
    chosen: list[object] = []
    result = invoke(
        ["run", str(plan), "--cwd", str(cwd), "--capabilities", str(path)],
        llama_server=lambda: chosen.append(True) or model,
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
    result = invoke(["run", "--storm", "--capabilities", str(tmp_path / "capabilities.json")])
    assert result.exit_code == 2
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "pass--capabilitieswithPLAN,notwith--storm" in re.sub(r"[\s│╭╮╰╯─]", "", plain)


def test_capabilities_applied_is_in_the_runs_events_with_counts_only(tmp_path: Path) -> None:
    writer, cwd, plan = _snapshot_run(tmp_path)
    (cwd / "CLAUDE.md").write_text("Run the gates.\n", encoding="utf-8")
    elsewhere = Path(os.path.realpath(tmp_path)) / "elsewhere"
    server = McpServerSpec("probe", "local", (sys.executable, FAKE_MCP_SERVER), None, ())
    path = writer.write(mcp_servers=(server,), folders=(elsewhere,))
    model = ScriptedModel([[_WRITE, ChatChunk(text=_DONE)]])
    result = invoke(
        ["run", str(plan), "--cwd", str(cwd), "--run-id", "r1", "--capabilities", str(path)],
        llama_server=lambda: model,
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
    argv = ["run", str(plan), "--cwd", str(cwd)]
    assert (
        invoke(
            [*argv, "--capabilities", str(path)],
            llama_server=lambda: ScriptedModel([]),
            runner_factory=RecordingRunner,
            gateway=RecordingGateway,
        ).exit_code
        == 0
    )
    assert (
        invoke(
            argv,
            llama_server=lambda: ScriptedModel([]),
            runner_factory=RecordingRunner,
            gateway=RecordingGateway,
        ).exit_code
        == 0
    )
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
    result = invoke(
        ["run", str(plan), "--cwd", str(cwd), "--run-id", "r2", "--capabilities", str(path)],
        llama_server=lambda: model,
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


def test_the_sovereign_engine_asks_its_memory_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GPTOSSLOOP_MODEL_BY_MEMORY", "1")
    settings = tmp_path / "gptossloop.toml"
    settings.write_text("", encoding="utf-8")
    monkeypatch.setenv("GPTOSSLOOP_CONFIG", str(settings))
    plan = tmp_path / "plan.md"
    plan.write_text("do it")
    seen: list[dict[str, object]] = []

    class Server:
        def inspect(self, _profile):  # type: ignore[no-untyped-def]
            return ServerInfo(Backend.LLAMA_CPP, Profiles.PORTABLE.name, "x", False, True)

        async def health(self, _info):  # type: ignore[no-untyped-def]
            return True

    class FakeRunner:
        def __init__(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
            pass

        async def run(self, **kwargs):  # type: ignore[no-untyped-def]
            seen.append(kwargs["model_selection"])
            return RunState(str(kwargs["run_id"]), status=RunStatus.COMPLETED)

    result = invoke(
        ["run", str(plan), "--cwd", str(tmp_path)],
        identity=ConfigSupport.gptossloop(),
        total_memory=lambda: 8 * 1024**3,
        llama_server=Server,
        runner_factory=FakeRunner,
    )
    assert result.exit_code == 0, result.output
    assert "gptossloop model: gemma4:e2b (8 GiB of memory is below" in result.stderr
    assert seen == [
        {
            "model": Profiles.PORTABLE.name,
            "reason": "the managed llama.cpp server loads its pinned profile",
        }
    ]


def test_an_attached_endpoint_records_the_chosen_model() -> None:
    config = replace(QwenConfig(), model="m:1", model_reason="r")
    profile = OpenAICompatServer("http://h:1/v1", "m:1").profile
    assert QwenloopApp._model_selection(config, profile) == {"model": "m:1", "reason": "r"}


def test_doctor_names_the_endpoint_model_and_why() -> None:
    result = invoke(
        ["doctor", "--base-url", "http://127.0.0.1:11434/v1", "--model", "m:1"],
        compat_server=endpoint(FakeHttp()),
    )
    assert "selected: m:1 (explicitly configured" in result.stdout
