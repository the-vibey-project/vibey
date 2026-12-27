# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import typer
from platformdirs import user_cache_path

from vibey.application.qwenloop.services.autonomous_runner import AutonomousRunner
from vibey.application.qwenloop.services.interfaces.ollama_model_probe_interface import (
    OllamaModelProbeInterface,
)
from vibey.application.qwenloop.services.interfaces.ollama_probe_interface import (
    OllamaProbeInterface,
)
from vibey.cli.qwenloop.services.interfaces.qwenloop_composition_interface import (
    QwenloopCompositionInterface,
)
from vibey.domain.qwenloop.models.runner_identity import RunnerIdentity
from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer
from vibey.infrastructure.qwenloop.controllers.open_ai_compat_server import OpenAICompatServer
from vibey.infrastructure.qwenloop.controllers.vllm_server import VllmServer
from vibey.infrastructure.qwenloop.repositories.model_cache import ModelCache
from vibey.infrastructure.qwenloop.services.dispatch_benchmark import DispatchBenchmark
from vibey.infrastructure.qwenloop.services.github import Github
from vibey.infrastructure.qwenloop.services.interfaces.github_interface import GithubInterface
from vibey.infrastructure.qwenloop.services.interfaces.schema_chat_interface import (
    SchemaChatInterface,
)
from vibey.infrastructure.qwenloop.services.mcp_gateway import McpGateway
from vibey.infrastructure.qwenloop.services.ollama_model_probe import OllamaModelProbe
from vibey.infrastructure.qwenloop.services.ollama_probe import OllamaProbe
from vibey.infrastructure.qwenloop.services.rabbit_mq_turn_worker import RabbitMqTurnWorker
from vibey.infrastructure.qwenloop.services.schema_chat import SchemaChat
from vibey.infrastructure.qwenloop.services.system_clock import SystemClock
from vibey.infrastructure.runners.services.memory_probe import MemoryProbe


@dataclass(frozen=True, slots=True)
class QwenloopComposition(QwenloopCompositionInterface):
    """Every outside collaborator the command line reads: the machine, the model servers,
    the runner, GitHub and the services beside them. Each default is read when the value is
    built, not at import. A test passes its own as typer's `ctx.obj`."""

    #: The composition `bind` found on the context of the command now running.
    _bound: ClassVar[ContextVar[QwenloopComposition | None]] = ContextVar(
        "qwenloop_composition", default=None
    )

    which: Callable[[str], str | None] = field(default_factory=lambda: shutil.which)
    system: Callable[[], str] = field(default_factory=lambda: platform.system)
    run: Callable[..., subprocess.CompletedProcess[str]] = field(
        default_factory=lambda: subprocess.run
    )
    kill: Callable[[int, int], None] = field(default_factory=lambda: os.kill)
    time_ns: Callable[[], int] = field(default_factory=lambda: time.time_ns)
    cache_path: Callable[[str], Path] = field(default_factory=lambda: user_cache_path)
    #: Who the command line says it is; None means the console script that started it.
    identity: RunnerIdentity | None = None
    llama_server: Callable[[], LlamaCppServer] = field(default_factory=lambda: LlamaCppServer)
    vllm_server: Callable[[], VllmServer] = field(default_factory=lambda: VllmServer)
    compat_server: Callable[..., OpenAICompatServer] = field(
        default_factory=lambda: OpenAICompatServer
    )
    runner_factory: Callable[..., AutonomousRunner] = field(
        default_factory=lambda: AutonomousRunner
    )
    ollama_probe: OllamaProbeInterface = field(default_factory=OllamaProbe)
    model_probe: OllamaModelProbeInterface = field(default_factory=OllamaModelProbe)
    github: GithubInterface = field(default_factory=Github)
    #: This machine's physical memory in bytes, or None (#383).
    total_memory: Callable[[], int | None] = field(
        default_factory=lambda: MemoryProbe().total_bytes
    )
    gateway: type[McpGateway] = field(default_factory=lambda: McpGateway)
    turn_worker: Callable[..., RabbitMqTurnWorker] = field(
        default_factory=lambda: RabbitMqTurnWorker
    )
    benchmark: type[DispatchBenchmark] = field(default_factory=lambda: DispatchBenchmark)
    model_cache: Callable[[], ModelCache] = field(default_factory=lambda: ModelCache)
    clock: Callable[[], SystemClock] = field(default_factory=lambda: SystemClock)
    schema_chat: Callable[[], SchemaChatInterface] = field(default_factory=lambda: SchemaChat)

    @classmethod
    def bind(cls, ctx: typer.Context) -> None:
        """Make the composition the caller put on `ctx.obj`, if any, the current one until
        the command ends."""
        given = ctx.find_object(QwenloopComposition)
        if given is not None:
            token = cls._bound.set(given)
            ctx.call_on_close(lambda: cls._bound.reset(token))

    @classmethod
    def current(cls) -> QwenloopComposition:
        """The bound composition, else production."""
        return cls._bound.get() or QwenloopComposition()
