# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess  # nosec B404
import time
import urllib.error
import uuid
from collections.abc import Callable, Mapping
from dataclasses import asdict, replace
from pathlib import Path
from typing import Annotated, cast

import typer

from vibey.application.qwenloop.services.backend_selector import BackendSelector
from vibey.application.qwenloop.services.default_model_selector import DefaultModelSelector
from vibey.application.qwenloop.services.interfaces.default_model_selector_interface import (
    DefaultModelSelectorInterface,
)
from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.application.qwenloop.services.storm import Storm
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.cli.qwenloop.controllers.interfaces.qwenloop_app_interface import QwenloopAppInterface
from vibey.cli.qwenloop.services.model_bench_command import ModelBenchCommand
from vibey.cli.qwenloop.services.qwenloop_composition import QwenloopComposition
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.backend_choice import BackendChoice
from vibey.domain.qwenloop.models.effort import Effort
from vibey.domain.qwenloop.models.hardware import Hardware
from vibey.domain.qwenloop.models.mcp_limits import McpLimits
from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.run_state import RunState
from vibey.domain.qwenloop.models.run_status import RunStatus
from vibey.domain.qwenloop.models.runner_identity import RunnerIdentity
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.domain.qwenloop.services.model_support import ModelSupport
from vibey.infrastructure.qwenloop.controllers.open_ai_compat_server import OpenAICompatServer
from vibey.infrastructure.qwenloop.controllers.open_ai_server import OpenAIServer
from vibey.infrastructure.qwenloop.models.capability_refused import CapabilityRefused
from vibey.infrastructure.qwenloop.models.profiles import Profiles
from vibey.infrastructure.qwenloop.repositories.file_run_store import FileRunStore
from vibey.infrastructure.qwenloop.repositories.interfaces.model_cache_interface import (
    ModelCacheInterface,
)
from vibey.infrastructure.qwenloop.repositories.model_cache import ModelCache
from vibey.infrastructure.qwenloop.services.capability_loader import CapabilityLoader
from vibey.infrastructure.qwenloop.services.direct_turn_dispatcher import DirectTurnDispatcher
from vibey.infrastructure.qwenloop.services.gutted_file_guard import GuttedFileGuard
from vibey.infrastructure.qwenloop.services.host_platform import HostPlatform
from vibey.infrastructure.qwenloop.services.hybrid_turn_multiplexer import HybridTurnMultiplexer
from vibey.infrastructure.qwenloop.services.interfaces.github_interface import GithubInterface
from vibey.infrastructure.qwenloop.services.interfaces.gutted_file_guard_interface import (
    GuttedFileGuardInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.loaded_capabilities_interface import (
    LoadedCapabilitiesInterface,
)
from vibey.infrastructure.qwenloop.services.rabbit_mq_turn_dispatcher import RabbitMqTurnDispatcher
from vibey.infrastructure.qwenloop.services.sandbox_tools import SandboxTools
from vibey.infrastructure.qwenloop.services.settings_loader import SettingsLoader
from vibey.infrastructure.qwenloop.services.shell_environment import ShellEnvironment


class QwenloopApp(QwenloopAppInterface):
    """The command line of this runner package's two engines (ADR-0064).

    `gptossloop` and `qwenloop` are the same commands over the same runner. They differ in who
    they are -- the name they print, the settings they read (`GPTOSSLOOP_*` or `QWENLOOP_*`, and
    a config file of their own) and the model an endpoint is asked for when nothing names one
    (`gpt-oss:20b` or `qwen3:14b`). Run records, the done marker and the verdict fence are the
    runner's own protocol and are shared: both write `.qwenloop/runs/`.
    """

    _DEFAULT_STORM_OWNER = "adammatthewsteinberger"

    _DEFAULT_STORM_AUTHOR = "Adam Matthew Steinberger"

    _DEFAULT_REPOS_ROOT = Path.home() / "git"

    _REDACTED = "<redacted>"

    EXIT_CODE_SIGTERM = 130

    EXIT_CODE_CONFIG = 78

    BackendOption = Annotated[
        Backend | None,
        typer.Option(
            "--backend",
            help="auto, llama.cpp, vllm, or openai-compat. Unset: config `backend`, else auto.",
        ),
    ]

    BaseUrlOption = Annotated[
        str | None,
        typer.Option(
            "--base-url",
            help="OpenAI-compatible base URL to attach to, /v1 included (e.g. Ollama's "
            "http://127.0.0.1:11434/v1). Unset: $GPTOSSLOOP_BASE_URL (gptossloop) or "
            "$QWENLOOP_BASE_URL (qwenloop), else config `base_url`.",
        ),
    ]

    ModelOption = Annotated[
        str | None,
        typer.Option(
            "--model",
            help="Model name the endpoint serves. Unset: $GPTOSSLOOP_MODEL or $QWENLOOP_MODEL, "
            f"else config `model`, else {ConfigSupport.DEFAULT_ENDPOINT_MODEL} (gptossloop) or "
            f"{ConfigSupport.DEFAULT_QWEN_ENDPOINT_MODEL} (qwenloop).",
        ),
    ]

    app = typer.Typer(name="qwenloop", no_args_is_help=True, add_completion=False)

    _identity: RunnerIdentity = ConfigSupport.qwenloop()

    model_app = typer.Typer(no_args_is_help=True)

    server_app = typer.Typer(no_args_is_help=True)

    tool_app = typer.Typer(no_args_is_help=True)

    app.add_typer(model_app, name="model")

    app.add_typer(server_app, name="server")

    app.add_typer(tool_app, name="tool")

    @staticmethod
    def _who() -> RunnerIdentity:
        return QwenloopComposition.current().identity or QwenloopApp._identity

    @staticmethod
    def _version(ctx: typer.Context, value: bool) -> None:
        if value:
            given = ctx.find_object(QwenloopComposition)
            identity = (given.identity if given else None) or QwenloopApp._identity
            typer.echo(f"{identity.name} {VibeyVersion.CURRENT}")
            raise typer.Exit()

    @staticmethod
    @app.callback()
    def root(
        ctx: typer.Context,
        version: Annotated[
            bool, typer.Option("--version", callback=QwenloopApp._version, is_eager=True)
        ] = False,
    ) -> None:
        del version
        QwenloopComposition.bind(ctx)

    @staticmethod
    @app.command()
    def run(
        plan: Annotated[Path | None, typer.Argument()] = None,
        run_id: str = typer.Option("", "--run-id"),
        cwd: Path = typer.Option(Path("."), "--cwd"),
        preset: str = typer.Option("standard", "--preset"),
        effort: str = typer.Option("standard", "--effort"),
        backend: QwenloopApp.BackendOption = None,
        max_turns: int | None = typer.Option(
            None, "--max-turns", help="Turn limit. Unset: config `max_turns`, else 40."
        ),
        max_attempts: int = typer.Option(
            3,
            "--max-attempts",
            min=1,
            max=10,
            help="CDD repair iterations per storm item before reporting a blocker.",
        ),
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
        storm: bool = typer.Option(
            False,
            "--storm",
            help="Sweep every repo's open backlog through this runner instead of running PLAN.",
        ),
        owner: str = typer.Option(
            _DEFAULT_STORM_OWNER, "--owner", help="GitHub owner --storm discovers repos under."
        ),
        repos_root: Path = typer.Option(
            _DEFAULT_REPOS_ROOT, "--repos-root", help="Directory --storm looks for cloned repos in."
        ),
        repo: list[str] = typer.Option(
            [], "--repo", help="Restrict --storm to this repo (repeatable); overrides discovery."
        ),
        author: str = typer.Option(
            _DEFAULT_STORM_AUTHOR,
            "--author",
            help="Author name --storm passes to vibey-gh paper/book.",
        ),
        desktop_notifications: bool = typer.Option(
            True,
            "--desktop-notifications/--no-desktop-notifications",
            hidden=True,
            help="Retired: the OS desktop channel is gone (ADR-0108 amendment). Accepted and ignored, so "
            "an older script or editor integration that still passes it keeps working.",
        ),
        capabilities: Path | None = typer.Option(
            None,
            "--capabilities",
            help="The run's capability document (capabilities.json), written by vibey: its skills, "
            "plugin commands, MCP servers and instruction files, and nothing else. A document that "
            "is refused exits 78 before any model starts.",
        ),
    ) -> None:
        del preset
        selected_effort = Effort.parse(effort)
        if storm:
            if plan is not None:
                raise typer.BadParameter("pass either PLAN or --storm, not both")
            if capabilities is not None:
                raise typer.BadParameter("pass --capabilities with PLAN, not with --storm")
            config = QwenloopApp._load_config(
                backend=backend, max_turns=max_turns, base_url=base_url, model=model
            )
            if max_turns is None and selected_effort is not Effort.STANDARD:
                config = replace(config, max_turns=selected_effort.default_max_turns)
            QwenloopApp._run_storm(
                owner=owner,
                repos_root=repos_root,
                repos=list(repo),
                author=author,
                config=config,
                max_attempts=max_attempts,
            )
            return
        if plan is None:
            raise typer.BadParameter("PLAN is required unless --storm is set")
        config = QwenloopApp._load_config(
            backend=backend, max_turns=max_turns, base_url=base_url, model=model
        )
        if max_turns is None and selected_effort is not Effort.STANDARD and config.max_turns == 40:
            config = replace(config, max_turns=selected_effort.default_max_turns)
        QwenloopApp._run_single(
            plan,
            run_id,
            cwd,
            config,
            capabilities=capabilities,
        )

    @staticmethod
    @app.command()
    def ask(
        system_file: Path = typer.Option(..., "--system-file"),
        user_file: Path = typer.Option(..., "--user-file"),
        schema_file: Path = typer.Option(..., "--schema-file"),
        num_ctx: int = typer.Option(..., "--num-ctx", min=1),
        num_predict: int | None = typer.Option(None, "--num-predict", min=1),
        think: str = typer.Option("", "--think"),
        timeout: int = typer.Option(600, "--timeout", min=1),
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        """Answer one schema-constrained question and print the server's reply (`vibey loop
        ask` runs this on a sovereignloop seat). Exit 65 when the server refuses it."""
        config = QwenloopApp._load_config(base_url=base_url, model=model)
        try:
            reply = (
                QwenloopComposition.current()
                .schema_chat()
                .ask(
                    endpoint=config.endpoint_url,
                    model=config.model,
                    system=system_file.read_text(encoding="utf-8"),
                    user=user_file.read_text(encoding="utf-8"),
                    schema=json.loads(schema_file.read_text(encoding="utf-8")),
                    num_ctx=num_ctx,
                    num_predict=num_predict,
                    think=think,
                    timeout=timeout,
                )
            )
        except urllib.error.HTTPError as error:
            said = error.read().decode("utf-8", errors="replace")[:500]
            typer.echo(f"HTTP {error.code}: {said}", err=True)
            raise typer.Exit(65) from error
        except (OSError, ValueError) as error:
            typer.echo(f"the model server gave no answer: {error}", err=True)
            raise typer.Exit(1) from error
        typer.echo(json.dumps(reply))

    @staticmethod
    def _load_config(**overrides: object) -> QwenConfig:
        """Layer the config file, the environment, and this command's flags into one config.

        Module-level for the reason every helper in this module is: typer commands are plain
        functions, and this is the step they share. A bad file or value exits 2 naming it.
        """
        try:
            config = SettingsLoader(os.environ, identity=QwenloopApp._who()).load(overrides)
        except (OSError, ValueError) as exc:
            raise typer.BadParameter(f"{QwenloopApp._who().name} configuration: {exc}") from exc
        return QwenloopApp._with_default_model(config)

    @staticmethod
    def _with_default_model(
        config: QwenConfig, *, selector: DefaultModelSelectorInterface | None = None
    ) -> QwenConfig:
        """`config` asking for the model this machine runs, said on stderr with the reason (#383).
        Only the sovereign default is chosen by memory; `qwenloop` keeps its own (ADR-0064)."""
        who = QwenloopApp._who()
        sovereign = who.default_model == ConfigSupport.DEFAULT_ENDPOINT_MODEL
        chosen = (
            selector
            or DefaultModelSelector(
                ModelCatalogue(),
                QwenloopComposition.current().total_memory,
                default_tag=who.default_model,
                default_entry="gpt-oss-20b" if sovereign else None,
            )
        ).select(config)
        typer.echo(f"{who.name} model: {chosen.model} ({chosen.reason})", err=True)
        return replace(config, model=chosen.model, model_reason=chosen.reason)

    @staticmethod
    def _model_selection(config: QwenConfig, profile: ModelProfile) -> dict[str, str]:
        """What the run records of the model it actually runs, and why."""
        if profile.backend is Backend.OPENAI_COMPAT:
            return {"model": config.model, "reason": config.model_reason}
        reason = f"the managed {profile.backend.value} server loads its pinned profile"
        return {"model": profile.name, "reason": reason}

    @staticmethod
    def _choose_tool_protocol(
        server: InferenceServerInterface,
        protocol: ToolProtocol,
        composition: QwenloopComposition | None = None,
    ) -> None:
        """Carry tool calls as text when the model has no native tool-calling.

        `text` always does; `native` never does. `auto` does for a model its Ollama positively
        reports without `tools`: sent a tool list, Ollama answers an error, and the model could
        not be driven at all. Unknown (an older Ollama, another server) stays native, since a
        model nothing says anything about is not one to second-guess. The text protocol is slower
        and less reliable, so the run says when it is in use (vibey ADR-0093).
        """
        if protocol is ToolProtocol.NATIVE or not isinstance(server, OpenAIServer):
            return
        if protocol is ToolProtocol.AUTO:
            if not isinstance(server, OpenAICompatServer):
                return
            machine = composition or QwenloopComposition.current()
            reported = machine.model_probe.capabilities(server.base_url, server.model)
            if reported is None or "tools" in reported:
                return
        server.text_tools = True
        typer.echo(
            f"{getattr(server, 'model', 'the model')}: carrying tool calls as text "
            "(no native tool-calling; slower and less reliable than native)",
            err=True,
        )

    @staticmethod
    def _select(
        config: QwenConfig, composition: QwenloopComposition | None = None
    ) -> BackendChoice:
        """The backend `config` resolves to on this machine (see `BackendSelector`).

        Only an unconfigured AUTO asks whether a local Ollama is running: an explicit backend
        or a configured endpoint already decides, and never pays the probe's round trip.
        """
        machine = composition or QwenloopComposition.current()
        ollama_available = (
            config.backend is Backend.AUTO
            and not config.endpoint_configured
            and machine.ollama_probe.available()
        )
        return BackendSelector().select(
            config.backend,
            Hardware(machine.system(), QwenloopApp._nvidia_vram(machine)),
            vllm_installed=machine.which("vllm") is not None,
            endpoint_configured=config.endpoint_configured,
            ollama_available=ollama_available,
        )

    @staticmethod
    def _attach(
        config: QwenConfig, composition: QwenloopComposition | None = None
    ) -> OpenAICompatServer:
        """The openai-compat endpoint `config` names, or Ollama's default address if none."""
        machine = composition or QwenloopComposition.current()
        return machine.compat_server(
            config.endpoint_url,
            config.model,
            api_key=SettingsLoader(os.environ, identity=QwenloopApp._who()).api_key,
            timeout_seconds=config.endpoint_timeout_seconds,
            context_window=config.context_window,
        )

    @staticmethod
    def _request_timeout(config: QwenConfig) -> float | None:
        """`idle_timeout_seconds` as a request timeout: 0 means wait indefinitely (#345).

        Module-level for the reason every helper here is: the typer commands share it.
        """
        return None if config.idle_timeout_seconds == 0 else float(config.idle_timeout_seconds)

    @staticmethod
    def _server_for(
        config: QwenConfig, composition: QwenloopComposition | None = None
    ) -> tuple[InferenceServerInterface, ModelProfile]:
        """The server and profile a run uses. The composition step `run`, `--storm`, and
        `server start` share, so an endpoint reaches all three through one abstraction."""
        machine = composition or QwenloopComposition.current()
        selected = QwenloopApp._select(config, machine).backend
        timeout = QwenloopApp._request_timeout(config)
        if selected is Backend.OPENAI_COMPAT:
            attached = QwenloopApp._attach(config, machine)
            attached.request_timeout_seconds = timeout
            return attached, attached.profile
        if selected is Backend.VLLM:
            vllm = machine.vllm_server()
            vllm.request_timeout_seconds = timeout
            return vllm, replace(Profiles.NVIDIA_BF16, context_window=config.context_window)
        llama = machine.llama_server()
        llama.request_timeout_seconds = timeout
        return llama, replace(Profiles.PORTABLE, context_window=config.context_window)

    @staticmethod
    def _public(info: ServerInfo) -> dict[str, object]:
        """`info` for printing. An attached endpoint's token is the operator's own API key,
        so it is never echoed; a managed server's is the per-launch one qwenloop minted."""
        data = asdict(info)
        if not info.owned and info.token:
            data["token"] = QwenloopApp._REDACTED
        return data

    @staticmethod
    def _run_single(
        plan: Path,
        run_id: str,
        cwd: Path,
        config: QwenConfig,
        *,
        capabilities: Path | None = None,
    ) -> None:
        actual_id = run_id or str(uuid.uuid4())
        # Read before any model server is chosen, started or asked anything (R3).
        loaded = None if capabilities is None else QwenloopApp._load_capabilities(capabilities, cwd)
        server, profile = QwenloopApp._server_for(config)
        try:
            QwenloopApp._choose_tool_protocol(server, config.tool_protocol)
            state = asyncio.run(
                QwenloopApp._run_plan(
                    server,
                    profile,
                    cwd,
                    actual_id,
                    plan.read_text(encoding="utf-8"),
                    config.max_turns,
                    startup_timeout_seconds=config.startup_timeout_seconds,
                    tool_limits=config.tools,
                    max_empty_reply_retries=config.max_empty_reply_retries,
                    max_recorded_argument_chars=config.max_recorded_argument_chars,
                    empty_reply_reasoning_excerpt_chars=config.empty_reply_reasoning_excerpt_chars,
                    max_tool_result_chars=config.max_tool_result_chars,
                    dispatcher=QwenloopApp._dispatcher_for(config),
                    mcp_limits=config.mcp,
                    capabilities=loaded,
                    shell_timeout_seconds=config.shell_timeout_seconds,
                    model_selection=QwenloopApp._model_selection(config, profile),
                )
            )
        except asyncio.CancelledError as exc:
            raise QwenloopApp._stopped() from exc
        except (OSError, RuntimeError) as exc:
            typer.echo(f"{QwenloopApp._who().name} unavailable: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        if state.status is RunStatus.WINDING_DOWN:
            raise typer.Exit(code=ModelSupport.EXIT_CODE_WIND_DOWN)
        if state.status is not RunStatus.COMPLETED:
            raise typer.Exit(code=1)

    @staticmethod
    def _load_capabilities(path: Path, cwd: Path) -> LoadedCapabilitiesInterface:
        """The run's capability snapshot, or exit 78 naming only the document's path (R3). Each
        notice -- an input folder this loop's tools cannot reach -- is said on stderr. Module-level
        for the reason every helper here is: the typer commands share it."""
        try:
            loaded = CapabilityLoader().load(path, cwd=cwd.resolve())
        except CapabilityRefused as exc:
            typer.echo(f"{QwenloopApp._who().name} cannot start: {exc}", err=True)
            raise typer.Exit(code=QwenloopApp.EXIT_CODE_CONFIG) from exc
        for notice in loaded.notices:
            typer.echo(f"{QwenloopApp._who().name}: {notice}", err=True)
        return loaded

    @staticmethod
    async def _run_plan(
        server: InferenceServerInterface,
        profile: ModelProfile,
        cwd: Path,
        run_id: str,
        plan_text: str,
        max_turns: int,
        *,
        startup_timeout_seconds: int,
        tool_limits: ToolLimits | None = None,
        max_empty_reply_retries: int = ConfigSupport.DEFAULT_MAX_EMPTY_REPLY_RETRIES,
        max_recorded_argument_chars: int = ConfigSupport.DEFAULT_MAX_RECORDED_ARGUMENT_CHARS,
        empty_reply_reasoning_excerpt_chars: int = ConfigSupport.DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS,
        max_tool_result_chars: int = ConfigSupport.DEFAULT_MAX_TOOL_RESULT_CHARS,
        dispatcher: object | None = None,
        mcp_limits: McpLimits | None = None,
        capabilities: LoadedCapabilitiesInterface | None = None,
        shell_timeout_seconds: float = 120.0,
        composition: QwenloopComposition | None = None,
        model_selection: Mapping[str, str] | None = None,
    ) -> RunState:
        """Start (or, for an attached endpoint, check) the server if it is not healthy, then
        drive one AutonomousRunner run to a verdict.

        With a capability snapshot (SP-LOOPS Phase 5, Task 8) the run reaches exactly the snapshot's
        MCP servers (R4), reads its skills and plugin commands on demand, answers each of those within
        `[loops] capability_answer_tokens` and the run's own result cut, carries the capability block
        in its system prompt, and records `capabilities.applied` first in its events. Without one it
        discovers the operator's own servers, as it always has.

        Every MCP server the run starts is closed when it ends, however it ends: completed, failed,
        wound down, raised, or stopped (SP-LOOPS Phase 5, R5). SIGTERM, which is how vibey stops a
        session, cancels this task so the `finally` runs; the handler is removed and the previous
        disposition restored when the run is over."""
        machine = composition or QwenloopComposition.current()
        limits = mcp_limits or McpLimits()
        client = (QwenloopApp._who().name, VibeyVersion.CURRENT)
        if capabilities is None:
            gateway = machine.gateway.discover(
                cwd,
                home=Path.home(),
                environ=os.environ,
                base_env=ShellEnvironment().build(),
                limits=limits,
                client=client,
            )
            answer_tokens = BundleSpec.DEFAULT_CAPABILITY_ANSWER_TOKENS
        else:
            gateway = machine.gateway.from_document(
                capabilities.document, cwd=cwd, environ=os.environ, limits=limits, client=client
            )
            answer_tokens = capabilities.document.capability_answer_tokens
        loop = asyncio.get_running_loop()
        previous = signal.getsignal(signal.SIGTERM)
        # `asyncio.run` runs this coroutine as a task, so there is always a current one.
        run_task = cast("asyncio.Task[RunState]", asyncio.current_task())
        loop.add_signal_handler(signal.SIGTERM, run_task.cancel)
        try:
            info = server.inspect(profile)
            if info is None or not await server.health(info):
                info = await server.start(profile)
                info = await QwenloopApp._wait_until_ready(
                    server,
                    info,
                    timeout_seconds=startup_timeout_seconds,
                    composition=machine,
                )
            tools = SandboxTools(
                cwd,
                limits=tool_limits,
                mcp=gateway,
                shelf=None if capabilities is None else capabilities.shelf,
                answer_chars=SandboxTools.answer_budget(answer_tokens, max_tool_result_chars),
                shell_timeout_seconds=shell_timeout_seconds,
            )
            runner = machine.runner_factory(
                server,
                FileRunStore(cwd),
                tools,
                clock=machine.clock(),
                dispatcher=dispatcher,
                host=HostPlatform(),
            )
            return await runner.run(
                run_id=run_id,
                plan=plan_text,
                cwd=cwd.resolve(),
                profile=profile,
                server_info=info,
                max_turns=max_turns,
                max_empty_reply_retries=max_empty_reply_retries,
                max_recorded_argument_chars=max_recorded_argument_chars,
                empty_reply_reasoning_excerpt_chars=empty_reply_reasoning_excerpt_chars,
                max_tool_result_chars=max_tool_result_chars,
                capabilities="" if capabilities is None else capabilities.prompt,
                opening_events=() if capabilities is None else (capabilities.event(),),
                model_selection=model_selection,
            )
        finally:
            loop.remove_signal_handler(signal.SIGTERM)
            signal.signal(signal.SIGTERM, signal.SIG_DFL if previous is None else previous)
            await gateway.aclose()

    @staticmethod
    def _stopped() -> typer.Exit:
        """What a run or a storm ends with once SIGTERM has cancelled it: the reason on stderr and
        128 + SIGTERM, the status a process stopped by that signal reports. Module-level for the
        reason every helper here is: the typer commands share it."""
        typer.echo(
            f"{QwenloopApp._who().name} stopped: SIGTERM ended the run, and its MCP servers were closed",
            err=True,
        )
        return typer.Exit(code=QwenloopApp.EXIT_CODE_SIGTERM)

    @staticmethod
    def _dispatcher_for(config: QwenConfig) -> object:
        """Compose the declared turn-sharing mode; direct remains the safe default."""
        mode = config.turn_dispatch_mode
        if mode == "auto":
            machine = QwenloopComposition.current()
            winner = machine.benchmark.load(
                machine.cache_path(QwenloopApp._who().name) / "dispatch-benchmark.json"
            )
            mode = winner or "direct"
        if mode == "rabbitmq":
            return RabbitMqTurnDispatcher(
                config.turn_queue_url, request_queue=config.turn_queue_name
            )
        if mode == "hybrid":
            return HybridTurnMultiplexer(concurrency=config.hybrid_concurrency)
        return DirectTurnDispatcher()

    @staticmethod
    def _discover_storm_repos(
        owner: str, repos_root: Path, composition: QwenloopComposition | None = None
    ) -> list[str]:
        """`gh`'s repos for `owner`, filtered to the ones actually cloned under `repos_root`."""
        machine = composition or QwenloopComposition.current()
        names = machine.github.list_repo_names(owner) or []
        return [name for name in names if (repos_root / name / ".git").is_dir()]

    @staticmethod
    def _tracked_repository_context(
        repo_dir: Path, composition: QwenloopComposition | None = None
    ) -> str:
        """Describe the actual tracked stack before a storm asks a model to edit it.

        Storm planning needs repository facts, not assumptions from an issue title. This
        helper is deliberately a fixed-argv, read-only `git ls-files` probe so the model
        sees manifests and source roots without receiving network access or a second
        implementation of repository discovery.
        """
        machine = composition or QwenloopComposition.current()
        git_path = machine.which("git")
        if git_path is None:
            return "- tracked-file probe unavailable: git is not installed; inspect the repository before editing."
        try:
            result = machine.run(  # nosec B603 - fixed git argv, read-only probe
                [git_path, "ls-files", "-z"],
                cwd=repo_dir,
                capture_output=True,
                check=False,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return (
                f"- tracked-file probe unavailable: {exc}; inspect the repository before editing."
            )
        if result.returncode != 0:
            detail = result.stderr.strip() or "git ls-files failed"
            return f"- tracked-file probe failed: {detail}; inspect the repository before editing."
        files = [path for path in result.stdout.split("\0") if path]
        if not files:
            return "- no tracked files were reported; do not invent a platform or source tree."
        manifests = [
            path
            for path in files
            if Path(path).name
            in {"pyproject.toml", "uv.lock", "package.json", "go.mod", "Cargo.toml"}
        ]
        roots = sorted({path.split("/", 1)[0] for path in files if "/" in path})
        suffixes = sorted({Path(path).suffix for path in files if Path(path).suffix})
        context = [
            f"- tracked manifests: {', '.join(manifests) or '(none)'}",
            f"- tracked top-level roots: {', '.join(roots) or '(root files only)'}",
            f"- tracked file types: {', '.join(suffixes) or '(none)'}",
        ]
        if not any(path == "go.mod" or path.endswith(".go") for path in files):
            context.append(
                "- no tracked Go manifest or Go source exists; do not invent a Go platform tree"
            )
        if any(path == "pyproject.toml" or path.endswith(".py") for path in files):
            context.append(
                "- Python is part of the tracked implementation; preserve its existing package and test layout"
            )
        return "\n".join(context)

    #: Added to the next attempt's plan after the guard put files back (#722).
    RESTORED_FILES_NOTICE = (
        "\n## Files restored after the previous attempt\n"
        "These files lost most of their lines to a whole-file rewrite and were restored "
        "from git: {paths}. Re-apply only your intended change to each, using the targeted "
        "replacement in the Lane editing rules.\n"
    )

    @staticmethod
    def _run_storm(
        *,
        owner: str,
        repos_root: Path,
        repos: list[str],
        author: str,
        config: QwenConfig,
        max_attempts: int,
        gutted_guard: GuttedFileGuardInterface | None = None,
        github: GithubInterface | None = None,
        server_for: Callable[[QwenConfig], tuple[InferenceServerInterface, ModelProfile]]
        | None = None,
    ) -> None:
        """Sweep each target repo one backlog item per bounded qwenloop run.

        A file an attempt gutted is restored, the next attempt is told, and that attempt is
        not counted as completed. The keyword arguments replace the production guard, GitHub
        reader and model server."""
        reader = github or QwenloopComposition.current().github
        targets = repos or QwenloopApp._discover_storm_repos(owner, repos_root)
        server, profile = (server_for or QwenloopApp._server_for)(config)
        guard = gutted_guard or GuttedFileGuard.from_config(config)

        attempted = 0
        completed = 0
        attempted_items = 0
        completed_items = 0
        for name in targets:
            repo_dir = repos_root / name
            if not (repo_dir / ".git").is_dir():
                typer.echo(f"skip {name}: not cloned at {repo_dir}")
                continue
            plans = Storm.build_item_plans(
                repo=name,
                issues=reader.list_open_issues(owner, name),
                pull_requests=reader.list_open_pull_requests(owner, name),
                author=author,
                repository_context=QwenloopApp._tracked_repository_context(repo_dir),
            )
            attempted += 1
            if not plans:
                completed += 1
                typer.echo(f"{name}\tno-open-items\t0")
                continue
            repo_success = True
            repo_failure: str | None = None
            repo_turns = 0
            for label, plan_text in plans:
                attempted_items += 1
                item_completed = False
                item_turns = 0
                for attempt in range(1, max_attempts + 1):
                    attempt_plan = plan_text
                    if attempt > 1:
                        attempt_plan += (
                            "\n## CDD repair iteration\n"
                            f"This is repair attempt {attempt} of {max_attempts} for the same item. "
                            "Inspect the current worktree and the prior evidence, preserve sound "
                            "changes, diagnose the failed criterion, and redirect any divergence "
                            "towards convergence. Do not abandon this item for another backlog item.\n"
                        )
                    try:
                        state = asyncio.run(
                            QwenloopApp._run_plan(
                                server,
                                profile,
                                repo_dir,
                                str(uuid.uuid4()),
                                attempt_plan,
                                config.max_turns,
                                startup_timeout_seconds=config.startup_timeout_seconds,
                                tool_limits=config.tools,
                                max_empty_reply_retries=config.max_empty_reply_retries,
                                max_recorded_argument_chars=config.max_recorded_argument_chars,
                                empty_reply_reasoning_excerpt_chars=(
                                    config.empty_reply_reasoning_excerpt_chars
                                ),
                                max_tool_result_chars=config.max_tool_result_chars,
                                mcp_limits=config.mcp,
                                shell_timeout_seconds=config.shell_timeout_seconds,
                                model_selection=QwenloopApp._model_selection(config, profile),
                            )
                        )
                    except asyncio.CancelledError as exc:
                        raise QwenloopApp._stopped() from exc
                    except (OSError, RuntimeError) as exc:
                        repo_success = False
                        repo_failure = str(exc)
                        typer.echo(f"{name} {label}\tunavailable\t{exc}")
                        break
                    repo_turns += state.turns
                    item_turns += state.turns
                    try:
                        restored = guard.restore_gutted(repo_dir)
                    except (OSError, subprocess.CalledProcessError) as exc:
                        restored = ()
                        typer.echo(f"{name} {label}\tguard-unavailable\t{exc}")
                    if restored:
                        paths = ", ".join(restored)
                        typer.echo(f"{name} {label}\trestored\t{paths}")
                        plan_text += QwenloopApp.RESTORED_FILES_NOTICE.format(paths=paths)
                    if state.status is RunStatus.COMPLETED and not restored:
                        completed_items += 1
                        item_completed = True
                        typer.echo(
                            f"{name} {label}\tcompleted\t{state.turns} "
                            f"(attempt {attempt}/{max_attempts})"
                        )
                        break
                    outcome = (
                        "claimed-complete-with-restored-files"
                        if state.status is RunStatus.COMPLETED
                        else state.status.value
                    )
                    typer.echo(
                        f"{name} {label}\tattempt {attempt}/{max_attempts}\t"
                        f"{outcome}\t{state.turns}"
                    )
                if repo_failure is not None:
                    break
                if not item_completed:
                    repo_success = False
                    typer.echo(f"{name} {label}\tfailed\t{item_turns}")
                    break
            if repo_failure is not None:
                typer.echo(f"{name}\tunavailable\t{repo_failure}")
            elif repo_success:
                completed += 1
                typer.echo(f"{name}\tcompleted\t{repo_turns}")
            else:
                typer.echo(f"{name}\tfailed\t{repo_turns}")
        typer.echo(
            f"qwenstorm complete: {completed}/{attempted} repos completed "
            f"({completed_items}/{attempted_items} items completed)"
        )

    @staticmethod
    @model_app.command("list")
    def model_list() -> None:
        for profile in Profiles.PROFILES.values():
            typer.echo(f"{profile.name}\t{profile.backend.value}\t{profile.quantization}")

    @staticmethod
    @model_app.command()
    def inspect(profile: str = Profiles.PORTABLE.name) -> None:
        selected = Profiles.PROFILES[profile]
        typer.echo(json.dumps(asdict(selected), default=str, indent=2))

    @staticmethod
    @model_app.command()
    def verify(
        entry: Annotated[
            str | None,
            typer.Argument(help="A catalogue entry, e.g. gpt-oss-20b. Unset: --profile."),
        ] = None,
        profile: str = Profiles.PORTABLE.name,
        backend: str = typer.Option("all", "--backend", help="all, llama.cpp or ollama."),
    ) -> None:
        """Prove an installed artifact is the pinned one."""
        if entry is not None:
            QwenloopApp._verify_catalogued(entry, backend)
            return
        try:
            typer.echo(
                str(QwenloopComposition.current().model_cache().verify(Profiles.PROFILES[profile]))
            )
        except (FileNotFoundError, ValueError) as exc:
            raise typer.BadParameter(str(exc)) from exc

    @staticmethod
    def _verify_catalogued(entry: str, backend: str) -> None:
        """Report on the catalogue entry named `entry`; exit 1 when a check failed."""
        if backend not in ("all", "llama.cpp", "ollama"):
            raise typer.BadParameter("--backend must be all, llama.cpp or ollama")
        try:
            selected = ModelCatalogue().get(entry)
        except KeyError as exc:
            raise typer.BadParameter(str(exc.args[0])) from exc
        lines, ok = QwenloopApp._verify_entry(selected, QwenloopApp._load_config(), backend=backend)
        for line in lines:
            typer.echo(line)
        if not ok:
            raise typer.Exit(code=1)

    @staticmethod
    def _verify_entry(
        entry: ModelEntry,
        config: QwenConfig,
        *,
        backend: str = "all",
        cache: ModelCacheInterface | None = None,
        served: Callable[[str], str] | None = None,
    ) -> tuple[list[str], bool]:
        """One report line per fact about `entry`'s artifacts, and whether each checked passed.

        An artifact the entry does not pin fails only when its backend was asked for by name.
        """
        name = QwenloopApp._identity.name
        lines: list[str] = []
        ok = True
        if backend in ("all", "llama.cpp"):
            gguf = entry.gguf
            if gguf is None:
                lines.append(f"llama.cpp: {entry.name} pins no GGUF")
                ok = ok and backend != "llama.cpp"
            else:
                try:
                    path = (cache or ModelCache()).verify(gguf)
                    lines.append(f"llama.cpp: {gguf.name} ok ({path})")
                except FileNotFoundError:
                    fix = (
                        f"{name} model install --profile portable"
                        if gguf.name == Profiles.PORTABLE.name
                        else f"none yet: {name} model install installs the portable profile only"
                    )
                    lines += [f"llama.cpp: {gguf.name} not installed", f"fix: {fix}"]
                    ok = False
                except ValueError as exc:
                    lines.append(f"llama.cpp: {gguf.name} FAILED: {exc}")
                    ok = False
        if backend in ("all", "ollama"):
            if entry.ollama is None:
                lines.append(f"ollama: {entry.name} pins no Ollama tag")
                ok = ok and backend != "ollama"
            else:
                tag = entry.ollama.tag
                check = served or (
                    lambda wanted: asyncio.run(
                        QwenloopApp._attach(replace(config, model=wanted)).check()
                    )
                )
                try:
                    lines.append(f"ollama: {check(tag)} served by {config.endpoint_url}")
                except RuntimeError as exc:
                    lines += [f"ollama: {tag} not served: {exc}", f"fix: ollama pull {tag}"]
                    ok = False
        lines += [f"{n}: never load-tested for {entry.name} (unverified)" for n in entry.unverified]
        return lines, ok

    @staticmethod
    def _doctor_model_lines(
        choice: BackendChoice, *, cache: ModelCacheInterface | None = None
    ) -> list[str]:
        """What a managed server would load, and whether it is on disk. Nothing is hashed."""
        profile = Profiles.NVIDIA_BF16 if choice.backend is Backend.VLLM else Profiles.PORTABLE
        lines = [
            f"backend: {choice.backend.value} ({choice.reason})",
            f"selected: {profile.name} "
            f"(the managed {profile.backend.value} server loads its pinned profile)",
        ]
        if profile.filename is None:
            return [
                *lines,
                "installed: through vLLM's own Hugging Face cache (doctor does not check it)",
            ]
        path = (cache or ModelCache()).installed(profile)
        if path is None:
            fix = f"fix: {QwenloopApp._identity.name} model install --profile portable"
            return [*lines, "installed: no", fix]
        return [*lines, f"installed: {path}"]

    @staticmethod
    @model_app.command()
    def install(profile: str = typer.Option("portable", "--profile")) -> None:
        selected = Profiles.PORTABLE if profile == "portable" else Profiles.NVIDIA_BF16
        if selected.filename is None:
            typer.echo(
                "Install the pinned BF16 snapshot through vLLM/Hugging Face, then run model verify."
            )
            return
        typer.echo(f"Installing explicit profile {selected.name}...")
        try:
            typer.echo(str(QwenloopComposition.current().model_cache().install(selected)))
        except (OSError, ValueError) as exc:
            raise typer.BadParameter(str(exc)) from exc

    @staticmethod
    @model_app.command()
    def remove(profile: str, yes: bool = typer.Option(False, "--yes")) -> None:
        if not yes:
            raise typer.BadParameter("pass --yes to remove a model profile")
        target = QwenloopComposition.current().cache_path("qwenloop") / "models" / profile
        if target.exists():
            raise typer.BadParameter(
                f"recoverable deletion is required; move this directory to Trash: {target}"
            )

    @staticmethod
    @model_app.command()
    def bench(
        entry: str,
        turns: Annotated[int, typer.Option("--turns", min=1)] = 10,
        repo: Annotated[Path, typer.Option("--repo")] = Path("."),
        evidence_file: Annotated[Path | None, typer.Option("--evidence-file")] = None,
        base_url: QwenloopApp.BaseUrlOption = None,
    ) -> None:
        """Replay a fixed session against a catalogue model and time every turn."""
        ModelBenchCommand(
            server_for=lambda tag: QwenloopApp._attach(
                QwenloopApp._load_config(base_url=base_url, model=tag)
            ),
        ).run(entry, turns=turns, repo=repo, evidence_file=evidence_file)

    @staticmethod
    @app.command()
    def doctor(
        backend: QwenloopApp.BackendOption = None,
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        """Exit 0 only when a run could start. With an endpoint configured that means it
        answers and serves the model; otherwise that llama-server or vllm is installed."""
        config = QwenloopApp._load_config(backend=backend, base_url=base_url, model=model)
        choice = QwenloopApp._select(config)
        if choice.backend is Backend.OPENAI_COMPAT:
            server = QwenloopApp._attach(config)
            selection = QwenloopApp._model_selection(config, server.profile)
            typer.echo(f"selected: {selection['model']} ({selection['reason']})")
            QwenloopApp._doctor_endpoint(server, choice)
            return
        for line in QwenloopApp._doctor_model_lines(choice):
            typer.echo(line)
        which = QwenloopComposition.current().which
        portable = which("llama-server") is not None
        nvidia = which("vllm") is not None
        typer.echo(f"llama-server: {'ok' if portable else 'missing'}")
        typer.echo(f"vllm: {'ok' if nvidia else 'missing'}")
        typer.echo(
            f"Models are never downloaded by doctor; run {QwenloopApp._who().name} model install explicitly."
        )
        if not portable and not nvidia:
            raise typer.Exit(code=1)

    @staticmethod
    def _doctor_endpoint(server: OpenAICompatServer, choice: BackendChoice) -> None:
        """Prove an attached endpoint is reachable and serves the model, or fail naming which."""
        typer.echo(f"backend: {choice.backend.value} ({choice.reason})")
        typer.echo(f"endpoint: {server.base_url}")
        try:
            served = asyncio.run(server.check())
        except RuntimeError as exc:
            typer.echo(f"model: {server.model} unavailable")
            typer.echo(f"{QwenloopApp._who().name} doctor: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"model: {served} ok")
        typer.echo("Models are never downloaded by doctor; the endpoint serves its own.")

    @staticmethod
    @app.command()
    def whoami() -> None:
        typer.echo(json.dumps({"identity": "local", "provider_dollars": 0, "owner": os.getuid()}))

    @staticmethod
    @app.command()
    def usage(cwd: Path = Path(".")) -> None:
        runs = cwd / ".qwenloop" / "runs"
        typer.echo(
            json.dumps(
                {"runs": len(list(runs.glob("*"))) if runs.exists() else 0, "provider_dollars": 0}
            )
        )

    @staticmethod
    def _control(run_id: str, payload: dict[str, object], cwd: Path) -> None:
        # A module-level helper because each typer command below is one: it writes one control
        # file, named by the time it was sent and then a random part, so the runner reads the
        # inbox in the order things were sent (`FileRunStore.take_prompts` sorts by name).
        inbox = cwd / ".qwenloop" / "runs" / run_id / "control" / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        target = inbox / f"{QwenloopComposition.current().time_ns():020d}-{uuid.uuid4().hex}.json"
        target.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    @staticmethod
    @app.command()
    def stop(run_id: str, cwd: Path = Path(".")) -> None:
        QwenloopApp._control(run_id, {"type": "stop"}, cwd)

    @staticmethod
    @app.command("wind-down")
    def wind_down(run_id: str, cwd: Path = Path(".")) -> None:
        QwenloopApp._control(run_id, {"type": "wind_down"}, cwd)

    @staticmethod
    @app.command()
    def prompt(run_id: str, text: str, cwd: Path = Path(".")) -> None:
        """Send the running run a follow-up; the model reads it at the start of its next turn."""
        QwenloopApp._control(run_id, {"type": "prompt", "text": text}, cwd)

    @staticmethod
    def _local_equivalent(name: str):  # type: ignore[no-untyped-def]
        def command() -> None:
            typer.echo(
                f"{name}: local {QwenloopApp._who().name} equivalent; see {QwenloopApp._who().name} status and run "
                "artifacts"
            )

        command.__name__ = name.replace("-", "_")
        return command

    for _name in (
        "resume",
        "status",
        "logs",
        "watch",
        "snapshot",
        "reset",
        "runs",
        "sessions",
        "threads",
        "agents",
        "savepoints",
        "unwind",
        "capacity",
        "models",
        "effort",
        "preset",
        "permission-mode",
        "approval",
        "sandbox",
        "cwd",
        "slash",
        "hooks",
        "config",
        "attach",
        "unattach",
        "folder",
        "skill",
        "plugin",
        "connector",
        "memory",
        "artifact",
        "github",
        "research",
        "web-search",
        "chat",
        "response",
        "voice",
        "speak",
        "cloud",
        "api",
    ):
        app.command(_name)(_local_equivalent(_name))

    @staticmethod
    @server_app.command("status")
    def server_status(
        backend: QwenloopApp.BackendOption = None,
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        config = QwenloopApp._load_config(backend=backend, base_url=base_url, model=model)
        if QwenloopApp._select(config).backend is Backend.OPENAI_COMPAT:
            attached = QwenloopApp._attach(config)
            info = attached.inspect(attached.profile)
            healthy = asyncio.run(attached.health(info))
            typer.echo(json.dumps(QwenloopApp._public(replace(info, healthy=healthy)), default=str))
            return
        machine = QwenloopComposition.current()
        managed = machine.llama_server().inspect(
            Profiles.PORTABLE
        ) or machine.vllm_server().inspect(Profiles.NVIDIA_BF16)
        typer.echo(
            json.dumps(QwenloopApp._public(managed) if managed else {"running": False}, default=str)
        )

    @staticmethod
    @server_app.command("start")
    def server_start(
        backend: QwenloopApp.BackendOption = None,
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        """Start the managed server, or check that the configured endpoint is ready."""
        config = QwenloopApp._load_config(backend=backend, base_url=base_url, model=model)
        server, profile = QwenloopApp._server_for(config)

        async def execute() -> None:
            info = await server.start(profile)
            ready = await QwenloopApp._wait_until_ready(
                server, info, timeout_seconds=config.startup_timeout_seconds
            )
            typer.echo(json.dumps(QwenloopApp._public(ready), default=str))

        try:
            asyncio.run(execute())
        except (OSError, RuntimeError, TimeoutError) as exc:
            typer.echo(f"{QwenloopApp._who().name} server unavailable: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    @staticmethod
    @server_app.command("turn-worker")
    def server_turn_worker(
        backend: QwenloopApp.BackendOption = None,
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        """Host the configured model behind the explicit RabbitMQ shared-turn mode."""
        config = QwenloopApp._load_config(backend=backend, base_url=base_url, model=model)
        if config.turn_dispatch_mode != "rabbitmq":
            typer.echo(
                "turn-worker requires turn_dispatch_mode = 'rabbitmq' and turn_queue_url",
                err=True,
            )
            raise typer.Exit(code=2)
        server, profile = QwenloopApp._server_for(config)

        async def execute() -> None:
            info = server.inspect(profile)
            if info is None or not await server.health(info):
                info = await server.start(profile)
                info = await QwenloopApp._wait_until_ready(
                    server, info, timeout_seconds=config.startup_timeout_seconds
                )
            await (
                QwenloopComposition.current()
                .turn_worker(config.turn_queue_url, request_queue=config.turn_queue_name)
                .serve(server, info)
            )

        try:
            asyncio.run(execute())
        except (OSError, RuntimeError, TimeoutError) as exc:
            typer.echo(f"{QwenloopApp._who().name} turn worker unavailable: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    @staticmethod
    @server_app.command("benchmark")
    def server_benchmark(
        samples: Annotated[int, typer.Option("--samples", min=1)] = 3,
        concurrency: Annotated[int, typer.Option("--concurrency", min=1)] = 2,
        backend: QwenloopApp.BackendOption = None,
        base_url: QwenloopApp.BaseUrlOption = None,
        model: QwenloopApp.ModelOption = None,
    ) -> None:
        """Measure direct versus hybrid dispatch and persist the faster local mode."""
        config = QwenloopApp._load_config(backend=backend, base_url=base_url, model=model)
        server, profile = QwenloopApp._server_for(config)

        async def execute() -> None:
            info = server.inspect(profile)
            if info is None or not await server.health(info):
                info = await server.start(profile)
                info = await QwenloopApp._wait_until_ready(
                    server, info, timeout_seconds=config.startup_timeout_seconds
                )
            rabbitmq = (
                RabbitMqTurnDispatcher(config.turn_queue_url, request_queue=config.turn_queue_name)
                if config.turn_queue_url.strip()
                else None
            )
            machine = QwenloopComposition.current()
            result = await machine.benchmark().run(
                server, info, samples=samples, concurrency=concurrency, rabbitmq=rabbitmq
            )
            path = machine.cache_path(QwenloopApp._who().name) / "dispatch-benchmark.json"
            machine.benchmark.save(result, path)
            typer.echo(json.dumps({**asdict(result), "path": str(path)}))

        try:
            asyncio.run(execute())
        except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
            typer.echo(f"{QwenloopApp._who().name} benchmark unavailable: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    @staticmethod
    @server_app.command("stop")
    def server_stop() -> None:
        async def execute() -> bool:
            stopped = False
            machine = QwenloopComposition.current()
            for server, profile in (
                (machine.llama_server(), Profiles.PORTABLE),
                (machine.vllm_server(), Profiles.NVIDIA_BF16),
            ):
                info = server.inspect(profile)
                if info is not None:
                    await server.stop(info)
                    stopped = True
            return stopped

        typer.echo("stopped" if asyncio.run(execute()) else "not running")

    @staticmethod
    @tool_app.command("approve")
    def tool_approve(name: str) -> None:
        typer.echo(f"approved for the active run: {name}")

    @staticmethod
    @tool_app.command("deny")
    def tool_deny(name: str) -> None:
        typer.echo(f"denied for the active run: {name}")

    @staticmethod
    def _nvidia_vram(composition: QwenloopComposition | None = None) -> int:
        machine = composition or QwenloopComposition.current()
        nvidia_smi = machine.which("nvidia-smi")
        if machine.system() != "Linux" or nvidia_smi is None:
            return 0
        try:
            # The executable is resolved to an absolute path and all arguments are fixed.
            result = machine.run(  # nosec B603
                [
                    nvidia_smi,
                    "--query-gpu=memory.free",
                    "--format=csv,noheader,nounits",
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=5,
            )
            free_mib = [int(line.strip()) for line in result.stdout.splitlines() if line.strip()]
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0
        return max(free_mib, default=0) * 1024 * 1024

    @staticmethod
    async def _wait_until_ready(
        server: InferenceServerInterface,
        info: ServerInfo,
        *,
        timeout_seconds: int,
        composition: QwenloopComposition | None = None,
    ) -> ServerInfo:
        machine = composition or QwenloopComposition.current()
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if await server.health(info):
                return info
            if info.pid is not None:
                try:
                    machine.kill(info.pid, 0)
                except ProcessLookupError as exc:
                    raise RuntimeError("inference server exited during startup") from exc
            await asyncio.sleep(0.25)
        raise TimeoutError(f"inference server did not become ready within {timeout_seconds}s")

    @staticmethod
    def main(args: list[str] | None = None) -> None:
        """`qwenloop`: this runner on a Qwen model (ADR-0064)."""
        QwenloopApp._run_as(ConfigSupport.qwenloop(), args)

    @staticmethod
    def gptoss_main(args: list[str] | None = None) -> None:
        """`gptossloop`: this runner on GPT-OSS, the sovereign default engine (ADR-0064)."""
        QwenloopApp._run_as(ConfigSupport.gptossloop(), args)

    @staticmethod
    def _run_as(identity: RunnerIdentity, args: list[str] | None = None) -> None:
        """Run the command line as `identity`, over `args` or the process's own arguments."""
        QwenloopApp._identity = identity
        QwenloopApp.app(args=args, prog_name=identity.name)
