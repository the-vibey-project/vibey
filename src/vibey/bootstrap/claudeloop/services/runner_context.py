# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Composition root — the only module permitted to know about every layer at
once. Wires concrete infrastructure adapters into application ports and hands
the assembled AutonomousRunner (or a lighter-weight use-case dependency) to
cli/. Nothing outside this file should import both a port name from
application/ports.py and its concrete infrastructure implementation."""

from __future__ import annotations

import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar

import click

from vibey.application.claudeloop.services.autonomous_runner import AutonomousRunner
from vibey.application.claudeloop.services.interfaces.agent_gateway_interface import (
    AgentGatewayInterface,
)
from vibey.application.claudeloop.services.interfaces.capacity_probe_interface import (
    CapacityProbeInterface,
)
from vibey.application.claudeloop.services.interfaces.doctor_environment_interface import (
    DoctorEnvironmentInterface,
)
from vibey.application.runners.services.interfaces.stream_ui_interface import StreamUiInterface
from vibey.bootstrap.claudeloop.services.interfaces.runner_context_interface import (
    RunnerContextInterface,
)
from vibey.capabilities.runners.services.instruction_file_reader import InstructionFileReader
from vibey.capabilities.runners.services.scrubbed_exec import ScrubbedExec
from vibey.capabilities.runners.services.snapshot_document_store import SnapshotDocumentStore
from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.domain.claudeloop.models.budget import Budget
from vibey.domain.claudeloop.models.log_plan import LogPlan
from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
from vibey.domain.claudeloop.models.slash_command import SlashCommand
from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig
from vibey.domain.claudeloop.services.applied_capabilities import AppliedCapabilities
from vibey.domain.claudeloop.services.mcp_config_translator import McpConfigTranslator
from vibey.domain.claudeloop.services.permission import Permission
from vibey.domain.claudeloop.services.work_plan import WorkPlan
from vibey.infrastructure.claudeloop.repositories.file_run_state_store import FileRunStateStore
from vibey.infrastructure.claudeloop.repositories.git_save_point_store import GitSavePointStore
from vibey.infrastructure.claudeloop.repositories.run_resource_store import RunResourceStore
from vibey.infrastructure.claudeloop.services.anyio_sleeper import AnyioSleeper
from vibey.infrastructure.claudeloop.services.backend_environment_resolver import (
    BackendEnvironmentResolver,
)
from vibey.infrastructure.claudeloop.services.capability_snapshot_applier import (
    CapabilitySnapshotApplier,
)
from vibey.infrastructure.claudeloop.services.chatter_log import ChatterLog
from vibey.infrastructure.claudeloop.services.claude_agent_gateway import ClaudeAgentGateway
from vibey.infrastructure.claudeloop.services.claude_capacity_probe import ClaudeCapacityProbe
from vibey.infrastructure.claudeloop.services.console_progress_reporter import (
    ConsoleProgressReporter,
)
from vibey.infrastructure.claudeloop.services.file_run_control import FileRunControl
from vibey.infrastructure.claudeloop.services.file_session_lock import FileSessionLock
from vibey.infrastructure.claudeloop.services.file_state_bus import FileStateBus
from vibey.infrastructure.claudeloop.services.interfaces.backend_environment_resolver_interface import (
    BackendEnvironmentResolverInterface,
)
from vibey.infrastructure.claudeloop.services.jsonl_audit_log import JsonlAuditLog
from vibey.infrastructure.claudeloop.services.jsonl_run_event_sink import JsonlRunEventSink
from vibey.infrastructure.claudeloop.services.logging import Logging
from vibey.infrastructure.claudeloop.services.real_doctor_environment import RealDoctorEnvironment
from vibey.infrastructure.claudeloop.services.resource_port_adapter import ResourcePortAdapter
from vibey.infrastructure.claudeloop.services.run_backend_history import RunBackendHistory
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.run_snapshot_builder import RunSnapshotBuilder
from vibey.infrastructure.claudeloop.services.rundir import Rundir
from vibey.infrastructure.claudeloop.services.runner_config import RunnerConfig
from vibey.infrastructure.claudeloop.services.scripted import Scripted
from vibey.infrastructure.claudeloop.services.sdk_session_catalog import SdkSessionCatalog
from vibey.infrastructure.claudeloop.services.stderr_notifier import StderrNotifier
from vibey.infrastructure.claudeloop.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.claudeloop.services.system_clock import SystemClock


@dataclass(frozen=True, slots=True)
class RunnerContext(RunnerContextInterface):
    runner: AutonomousRunner
    gateway: AgentGatewayInterface
    run_dir: RunDirectory
    run_id: str
    trace_id: str
    # The run's capability snapshot, when one was named with --capabilities.
    applied: AppliedCapabilities | None = None

    @staticmethod
    def build_runner(
        *,
        cwd: Path,
        config: RunnerConfig,
        session_id: str | None = None,
        resume: str | None = None,
        continue_conversation: bool = False,
        log_file: Path | None = None,
        plan: WorkPlan | None = None,
        plan_path: Path | None = None,
        stream_ui: StreamUiInterface | None = None,
        attach: list[Path] | None = None,
        add_folders: list[Path] | None = None,
        skills: list[str] | None = None,
        plugins: list[str] | None = None,
        connectors: dict[str, Any] | None = None,
        from_github: str | None = None,
        import_issue: str | None = None,
        slash: str | None = None,
        run_id: str | None = None,
        append_system_prompt: str | None = None,
        wind_down_at: datetime | None = None,
        capabilities: Path | None = None,
        allow_api_key: bool = False,
        strict_mcp: bool = False,
        confine_writes: bool = False,
        no_save_points: bool = False,
    ) -> RunnerContext:
        # Resolve the backend before anything touches disk: a profile whose
        # auth_token_env is unset must fail as a usage error, not leave a run behind.
        resolver = RunnerContext.build_backend_resolver(allow_api_key=allow_api_key)
        backend_runtime = resolver.runtime(config.backend)
        backend_identity = resolver.identity(config.backend)
        # The run's capability snapshot, read (and checked against the flags) before anything
        # touches disk too: a refused document or a clashing flag leaves no run behind (R9, R12).
        applied: AppliedCapabilities | None = None
        if capabilities is not None:
            applier = CapabilitySnapshotApplier(
                SnapshotDocumentStore(),
                local_backend=config.backend.is_local,
                # A local MCP server starts through the scrubbed launcher, run by this same
                # interpreter, so it is always the launcher this install ships (R7). `-I` comes with
                # it: nothing in the worktree, where the server starts, runs before the scrub.
                mcp=McpConfigTranslator((sys.executable, *ScrubbedExec.LAUNCHER_ARGS)),
                environ=os.environ,
                logger=StructlogAppLogger(component="capabilities"),
                instructions=InstructionFileReader(),
            )
            # The repository's CLAUDE.md and AGENTS.md come from the run's own folder (R8).
            applied = applier.load(capabilities, cwd=cwd)
            applier.check_flags(
                applied, connectors=list(connectors or {}), web_search=config.web_search
            )
        # Asked now, or by an earlier run of the session being resumed (read before this
        # run has a directory of its own).
        strict_mcp = strict_mcp or (
            resume is not None and RunBackendHistory(cwd).asked_strict_mcp(resume)
        )
        confine_writes = confine_writes or (
            resume is not None and RunBackendHistory(cwd).asked_confine_writes(resume)
        )
        run_dir = RunDirectory.create(
            Rundir.runs_root_for(cwd), cwd=cwd, plan_path=plan_path, run_id=run_id
        )
        run_dir.update_meta(
            backend=str(backend_identity),
            profile=config.backend.name,
            # Names only, so a mid-run `connector add` can refuse a clash before it is queued (R12).
            snapshot_mcp_servers=list(applied.mcp_servers) if applied is not None else [],
            strict_mcp=strict_mcp,
            confine_writes=confine_writes,
        )
        run_id = run_dir.read_meta().run_id
        trace_id = str(uuid.uuid4())
        profile = config.resolved_profile()
        log_chatter = config.effective_log_chatter()
        include_partial = config.effective_partial_messages()
        permission_mode = Permission.parse_user_permission_mode(config.permission_mode)

        resource_store = RunResourceStore(run_dir.resources_root)
        resource_store.ensure()
        resource_store.set_flag(
            permission_mode=permission_mode,
            cwd=str(cwd.resolve()),
            web_search=config.web_search,
            deep_research=config.deep_research,
            cli_system_prompt_append=append_system_prompt or "",
        )
        for path in attach or []:
            resource_store.attach(path)
        for folder in add_folders or []:
            resource_store.add_folder(str(folder))
        for skill in skills or []:
            resource_store.add_skill(skill)
        for plugin in plugins or []:
            resource_store.add_plugin(plugin)
        for name, cfg in (connectors or {}).items():
            resource_store.set_connector(name, cfg if isinstance(cfg, dict) else {"url": str(cfg)})
        resources = ResourcePortAdapter(resource_store)
        if from_github:
            resources.apply_mutate(action="add", kind="github", value=from_github)
        if import_issue:
            resources.apply_mutate(action="add", kind="issue", value=import_issue)

        event_sink = JsonlRunEventSink(run_dir.events_path, run_id=run_id, trace_id=trace_id)
        event_sink.bind(trace_id=trace_id)
        delta_seq = {"n": 0}
        ui = stream_ui

        def _on_event(event: dict[str, object]) -> None:
            if event.get("chatter") == "delta" or (
                event.get("type") == "StreamEvent" and event.get("delta_text")
            ):
                delta_seq["n"] += 1
                text = str(event.get("delta_text") or "")
                turn_id = str(event.get("turn_id") or "")
                seq_raw = event.get("seq")
                seq = int(seq_raw) if isinstance(seq_raw, int) else delta_seq["n"]
                payload = {
                    "text": text,
                    "seq": seq,
                }
                event_sink.emit("chatter.delta", payload)
                if ui is not None:
                    ui.on_delta(text, turn_id=turn_id, seq=seq)
                return
            tools_raw = event.get("tools")
            if event.get("type") == "AssistantMessage" and isinstance(tools_raw, list):
                mode = log_chatter
                for tool in tools_raw:
                    if isinstance(tool, dict):
                        name = str(tool.get("name") or "tool")
                        summarized = ChatterLog.summarize_tool(name, tool, mode=mode)
                        if summarized is not None:
                            event_sink.emit("chatter.tool", summarized)
                            if ui is not None:
                                ui.on_tool(name, str(summarized.get("preview") or name))
            event_sink.emit("sdk.message", event)

        # Test-only: CLAUDELOOP_ALLOW_TEST_AGENT=1 + CLAUDELOOP_TEST_AGENT_SCRIPT
        # swap the real Claude adapters for a JSON-scripted pair. Never a user feature.
        scripted = Scripted.resolve_test_agent_from_env(on_event=_on_event)
        gateway: AgentGatewayInterface
        probe: CapacityProbeInterface
        app_log = StructlogAppLogger(component="bootstrap", run_id=run_id, trace_id=trace_id)
        if scripted is not None:
            gateway, probe = scripted
            app_log.warning(
                "test_agent.active",
                detail="CLAUDELOOP_TEST_AGENT_SCRIPT is active — not for production",
            )
        else:
            snap = resource_store.snapshot()
            gw_payload = resources.gateway_payload()
            gateway = ClaudeAgentGateway(
                cwd=str(cwd),
                session_id=session_id,
                resume=resume,
                continue_conversation=continue_conversation,
                max_turns=config.max_turns,
                max_budget_usd=config.max_dollars,
                retry_watchdog=config.retry_watchdog,
                model=profile.model,
                effort=profile.effort,
                on_event=_on_event,
                max_buffer_size=config.max_buffer_size,
                include_partial_messages=include_partial,
                permission_mode=permission_mode,
                add_dirs=list(gw_payload["add_dirs"]),
                skills=list(snap.skills) or None,
                plugins=list(snap.plugins),
                mcp_servers=dict(snap.connectors) or None,
                system_prompt_append=str(gw_payload.get("system_prompt_append") or ""),
                allowed_tools=list(gw_payload.get("allowed_tools") or []) or None,
                tool_approval_timeout=config.tool_approval_timeout_seconds,
                backend=backend_runtime,
                applied=applied,
                strict_mcp=strict_mcp,
                confine_writes=confine_writes,
            )
            probe = ClaudeCapacityProbe(
                cwd=str(cwd),
                on_event=_on_event,
                max_buffer_size=config.max_buffer_size,
                model=profile.model,
                backend=backend_runtime,
            )
        app_log.info(
            "runner.config",
            max_turns=config.max_turns,
            max_dollars=config.max_dollars,
            max_wait_seconds=config.max_wait_seconds,
            model=profile.model,
            effort=profile.effort,
            preset=profile.preset,
            auto_model=config.auto_model,
            permission_mode=permission_mode,
            log_chatter=log_chatter,
            max_buffer_size=config.max_buffer_size,
            done_marker=config.done_marker,
            retry_watchdog=config.retry_watchdog,
            cwd=str(cwd),
            backend=str(backend_identity),
            profile=config.backend.name,
            cost_mode=backend_runtime.cost_mode,
        )
        clock = SystemClock()
        sleeper = AnyioSleeper(clock)

        # Audit JSONL is always under the run dir — never the structlog --log-file path.
        audit_log = JsonlAuditLog(run_dir.root / "audit.jsonl", run_id=run_id)
        progress = ConsoleProgressReporter()
        notifier = StderrNotifier()
        state_store = FileRunStateStore(cwd / ".claudeloop" / "state")
        session_lock = FileSessionLock(cwd / ".claudeloop" / "locks")
        run_control = FileRunControl(run_dir.inbox)
        # None for a run that must not commit in the folder it works in.
        save_points = (
            None
            if no_save_points
            else GitSavePointStore(cwd=cwd, index_path=run_dir.savepoints_path)
        )
        state_bus = FileStateBus(
            status_path=run_dir.root / "status.json",
            bus_path=run_dir.root / "bus.jsonl",
            run_id=run_id,
        )
        snapshot_sink = RunSnapshotBuilder(run_dir, state_bus=state_bus)

        budget = Budget(
            max_turns=config.max_turns,
            max_dollars=config.max_dollars,
            max_attempts=config.max_attempts,
        )
        wait_policy = WaitPolicyConfig(
            credits_probe_interval=timedelta(seconds=config.credits_probe_interval_seconds),
            credits_probe_ceiling=timedelta(seconds=config.credits_probe_ceiling_seconds),
            window_probe_interval=timedelta(seconds=config.window_probe_interval_seconds),
            reset_grace=timedelta(seconds=config.reset_grace_seconds),
            max_wait=(
                timedelta(seconds=config.max_wait_seconds)
                if config.max_wait_seconds is not None
                else None
            ),
        )
        progress_wait = ProgressWaitConfig(
            initial_seconds=config.progress_wait_initial_seconds,
            factor=config.progress_wait_factor,
            ceiling_seconds=config.progress_wait_ceiling_seconds,
        )

        def _meta_updater(**kwargs: Any) -> None:
            run_dir.update_meta(**kwargs)

        runner = AutonomousRunner(
            agent_gateway=gateway,
            capacity_probe=probe,
            clock=clock,
            sleeper=sleeper,
            audit_log=audit_log,
            progress=progress,
            budget=budget,
            wait_policy=wait_policy,
            progress_wait=progress_wait,
            done_marker=config.done_marker,
            done_marker_fallback=backend_runtime.done_marker_fallback,
            run_id=run_id,
            notifier=notifier,
            run_control=run_control,
            event_sink=event_sink,
            state_store=state_store,
            session_lock=session_lock,
            save_points=save_points,
            plan=plan,
            stop_summary_writer=run_dir.write_stop_summary,
            handoff_marker_writer=run_dir.write_handoff_marker,
            wind_down_at=wind_down_at,
            meta_updater=_meta_updater,
            events_path=str(run_dir.events_path),
            state_bus=state_bus,
            logger=StructlogAppLogger(
                Logging.get_logger(component="runner", run_id=run_id, trace_id=trace_id)
            ),
            trace_id=trace_id,
            profile=profile,
            aliases=config.aliases(),
            auto_model=config.auto_model,
            log_chatter=log_chatter,
            stream_ui=ui,
            max_dollars=config.max_dollars,
            run_resources=resources,
            permission_mode=permission_mode,
            snapshot_sink=snapshot_sink,
            known_session_id=resume or session_id,
        )
        if slash:
            run_control.enqueue(SlashCommand(text=slash))
        # log_file is reserved for structlog (configure_logging); keep unused here
        # so callers can pass it without colliding with audit JSONL.
        del log_file
        return RunnerContext(
            runner=runner,
            gateway=gateway,
            run_dir=run_dir,
            run_id=run_id,
            trace_id=trace_id,
            applied=applied,
        )

    @staticmethod
    def build_session_catalog() -> SdkSessionCatalog:
        return SdkSessionCatalog()

    @staticmethod
    def build_doctor_environment() -> DoctorEnvironmentInterface:
        return RealDoctorEnvironment()

    @staticmethod
    def build_backend_resolver(
        *, allow_api_key: bool = False
    ) -> BackendEnvironmentResolverInterface:
        return BackendEnvironmentResolver(allow_api_key=allow_api_key)

    @staticmethod
    def check_resume_backend(*, cwd: Path, session_id: str, config: RunnerConfig) -> None:
        """Refuse to resume a session against a backend other than the one it last ran
        on. Raises BackendProfileError (a ValueError) naming both."""
        previous = RunBackendHistory(cwd).last_backend(session_id)
        current = RunnerContext.build_backend_resolver().identity(config.backend)
        refusal = current.resume_refusal(previous)
        if refusal is not None:
            raise BackendProfileError(f"refusing to resume {session_id}: {refusal}")

    _CACHED_API_GROUP: ClassVar[click.Group | None] = None

    @staticmethod
    def build_api_click_group() -> click.Group:
        from vibey.infrastructure.claudeloop.controllers.binder import Binder

        pass
        if RunnerContext._CACHED_API_GROUP is None:
            RunnerContext._CACHED_API_GROUP = Binder.build_api_click_group()
        return RunnerContext._CACHED_API_GROUP

    @staticmethod
    def configure_cli_logging(*, plan: LogPlan, log_file: Path | None = None) -> None:
        """Apply the resolved -v / -q / --log-level plan to this process."""
        Logging.configure_logging(log_file=log_file, level=plan.level)
        Logging.apply_third_party_level(plan)
