# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import typer

from vibey.cli.claudeloop.services.asyncio import Asyncio
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
from vibey.cli.claudeloop.services.interfaces.claudeloop_composition_interface import (
    ClaudeloopCompositionInterface,
)
from vibey.cli.claudeloop.services.interfaces.run_interface import RunInterface
from vibey.cli.claudeloop.services.run_outcome_reporter import RunOutcomeReporter
from vibey.cli.claudeloop.services.time_parse import TimeParse
from vibey.domain.claudeloop.models.capability_snapshot_refused import CapabilitySnapshotRefused
from vibey.domain.claudeloop.models.invalid_plan_error import InvalidPlanError
from vibey.domain.claudeloop.services.applied_capabilities import AppliedCapabilities
from vibey.domain.claudeloop.services.handoff_marker import HandoffMarker
from vibey.infrastructure.claudeloop.services.buffering_stream_ui import BufferingStreamUi
from vibey.infrastructure.claudeloop.services.jsonl_run_event_sink import JsonlRunEventSink


class Run(RunInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.run`."""

    @staticmethod
    def _parse_connector(spec: str) -> tuple[str, Any]:
        if "=" not in spec:
            raise ValueError(f"connector must be NAME=JSON or NAME=url, got {spec!r}")
        name, _, value = spec.partition("=")
        name = name.strip()
        value = value.strip()
        if not name:
            raise ValueError(f"connector name must not be blank in {spec!r}")
        if value.startswith("{"):
            return name, json.loads(value)
        return name, {"url": value}

    @staticmethod
    def run(
        ctx: typer.Context,
        plan_file: Path = typer.Argument(
            ..., exists=True, readable=True, help="Markdown plan file to seed a fresh session with"
        ),
        run_id: str | None = typer.Option(
            None,
            "--run-id",
            help="Name this run instead of generating an id (lets a supervisor attach while it runs)",
        ),
        cwd_dir: Path | None = typer.Option(
            None,
            "--cwd",
            exists=True,
            file_okay=False,
            help="Effective working directory for bootstrap (default: current directory)",
        ),
        attach: list[Path] = typer.Option(
            None, "--attach", help="Attach file or directory (repeatable)"
        ),
        add_folder: list[Path] = typer.Option(
            None, "--add-folder", help="Extra workspace folder (repeatable)"
        ),
        from_github: str | None = typer.Option(
            None, "--from-github", help="GitHub repo OWNER/REPO[@REF]"
        ),
        skill: list[str] = typer.Option(None, "--skill", help="Skill name (repeatable)"),
        plugin: list[str] = typer.Option(None, "--plugin", help="Plugin name (repeatable)"),
        connector: list[str] = typer.Option(
            None, "--connector", help="Connector NAME=JSON or NAME=url (repeatable)"
        ),
        append_system_prompt: list[str] = typer.Option(
            None, "--append-system-prompt", help="Append text to the system prompt (repeatable)"
        ),
        import_issue: str | None = typer.Option(
            None, "--import-issue", help="GitHub issue OWNER/REPO#N"
        ),
        web_search: bool = typer.Option(False, "--web-search", help="Enable web search tools"),
        deep_research: bool = typer.Option(
            False, "--deep-research", help="Enable deep research mode"
        ),
        permission_mode: str = typer.Option(
            "bypass", "--permission-mode", help="Permission mode for the agent SDK"
        ),
        slash: str | None = typer.Option(
            None, "--slash", help="Initial slash command (must start with /)"
        ),
        max_turns: int | None = typer.Option(None, "--max-turns"),
        max_dollars: float | None = typer.Option(None, "--max-dollars"),
        max_wait_seconds: float | None = typer.Option(None, "--max-wait"),
        profile: str | None = typer.Option(
            None,
            "--profile",
            help="Backend profile: a [profiles.NAME] config table, e.g. a local Ollama (default: Anthropic)",
        ),
        model: str | None = typer.Option(
            None, "--model", help="Alias (low|medium|high) or raw Anthropic model id"
        ),
        effort: str | None = typer.Option(
            None, "--effort", help="Effort: low|medium|high|xhigh|max (default medium)"
        ),
        preset: str | None = typer.Option(
            None, "--preset", help="Preset low|medium|high (sets model+effort; flags override)"
        ),
        continue_prompt: str | None = typer.Option(
            None,
            "--continue-prompt",
            help="Prompt used on subsequent turns (default: continue where you left off)",
        ),
        done_marker: str | None = typer.Option(
            None, "--done-marker", help="Fallback completion marker substring"
        ),
        log_level: str = typer.Option("INFO", "--log-level"),
        log_file: Path | None = typer.Option(
            None,
            "--log-file",
            help="structlog JSON file (separate from per-run audit/events under .claudeloop/runs/)",
        ),
        log_chatter: str | None = typer.Option(
            None, "--log-chatter", help="Chatter verbosity: full|summary|off"
        ),
        auto_model: bool = typer.Option(
            True,
            "--auto-model/--no-auto-model",
            help="Automatic model/effort escalate and cost-aware downgrade (default on)",
        ),
        stream_ui: bool = typer.Option(
            False,
            "--stream-ui",
            help="Full-screen Textual multi-pane token stream UI (requires a TTY)",
        ),
        max_buffer_size: int | None = typer.Option(
            None,
            "--max-buffer-size",
            help=(
                "Claude Agent SDK JSON message buffer in bytes (default 50MiB). "
                "Raise if you see 'JSON message exceeded maximum buffer size of 1048576'."
            ),
        ),
        wind_down_at_spec: str | None = typer.Option(
            None,
            "--wind-down-at",
            help="Wind down at this deadline (ISO8601 timestamp or +duration like +2h, +90m)",
        ),
        allow_api_key: bool = typer.Option(
            False,
            "--allow-api-key",
            help=(
                "Let Claude Code use ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN from the environment. "
                "Off by default: the run uses your subscription, and an API key would bill API tokens"
            ),
        ),
        capabilities: Path | None = typer.Option(
            None,
            "--capabilities",
            help=(
                "The run's locked capability document (written by the conductor): its plugins, "
                "skills and folders, with no user, project or local Claude settings. Exit 78 when "
                "it is refused"
            ),
        ),
        strict_mcp: bool = typer.Option(
            False,
            "--strict-mcp",
            help=(
                "Use only the MCP servers this run is given (--connector, --capabilities): none "
                "from your Claude settings, plugins or claude.ai connectors. Kept on resume"
            ),
        ),
        confine_writes: bool = typer.Option(
            False,
            "--confine-writes",
            help=(
                "Refuse file edits outside this run's folder, --add-folder folders and the "
                "temporary folder. Shell commands are not judged. Kept on resume"
            ),
        ),
        no_save_points: bool = typer.Option(
            False,
            "--no-save-points",
            help="Commit nothing: no save point is made in the repository this run works in",
        ),
    ) -> None:
        """Seed a brand-new Claude Code session from PLAN_FILE and run it
        autonomously to completion — across turns, across rate-limit windows,
        across a credits top-up — never blocking on a human. See
        docs/guides/autonomous-runs.md."""
        Run._run(
            composition=ClaudeloopComposition.current(ctx),
            plan_file=plan_file,
            run_id=run_id,
            cwd_dir=cwd_dir,
            attach=attach,
            add_folder=add_folder,
            from_github=from_github,
            skills=skill,
            plugins=plugin,
            connectors=connector,
            append_system_prompts=append_system_prompt,
            import_issue=import_issue,
            web_search=web_search,
            deep_research=deep_research,
            permission_mode=permission_mode,
            slash=slash,
            max_turns=max_turns,
            max_dollars=max_dollars,
            max_wait_seconds=max_wait_seconds,
            profile=profile,
            model=model,
            effort=effort,
            preset=preset,
            continue_prompt=continue_prompt,
            done_marker=done_marker,
            log_level=log_level,
            log_file=log_file,
            log_chatter=log_chatter,
            auto_model=auto_model,
            stream_ui=stream_ui,
            max_buffer_size=max_buffer_size,
            wind_down_at_spec=wind_down_at_spec,
            capabilities=capabilities,
            allow_api_key=allow_api_key,
            strict_mcp=strict_mcp,
            confine_writes=confine_writes,
            no_save_points=no_save_points,
        )

    @staticmethod
    @Asyncio.async_command
    async def _run(
        *,
        composition: ClaudeloopCompositionInterface,
        plan_file: Path,
        run_id: str | None,
        cwd_dir: Path | None,
        attach: list[Path] | None,
        add_folder: list[Path] | None,
        from_github: str | None,
        skills: list[str] | None,
        plugins: list[str] | None,
        connectors: list[str] | None,
        append_system_prompts: list[str] | None,
        import_issue: str | None,
        web_search: bool,
        deep_research: bool,
        permission_mode: str,
        slash: str | None,
        max_turns: int | None,
        max_dollars: float | None,
        max_wait_seconds: float | None,
        profile: str | None,
        model: str | None,
        effort: str | None,
        preset: str | None,
        continue_prompt: str | None,
        done_marker: str | None,
        log_level: str,
        log_file: Path | None,
        log_chatter: str | None,
        auto_model: bool,
        stream_ui: bool,
        max_buffer_size: int | None,
        wind_down_at_spec: str | None,
        capabilities: Path | None = None,
        allow_api_key: bool = False,
        strict_mcp: bool = False,
        confine_writes: bool = False,
        no_save_points: bool = False,
    ) -> None:
        cwd = cwd_dir.resolve() if cwd_dir is not None else Path.cwd()
        wind_down_at: datetime | None = None
        if wind_down_at_spec is not None:
            try:
                wind_down_at = TimeParse.parse_wind_down_at(
                    wind_down_at_spec, now=datetime.now(UTC)
                )
            except ValueError as exc:
                typer.echo(f"Invalid --wind-down-at: {exc}", err=True)
                raise typer.Exit(code=2) from exc
        connector_map: dict[str, Any] = {}
        if connectors:
            for spec in connectors:
                try:
                    name, cfg = Run._parse_connector(spec)
                except (ValueError, json.JSONDecodeError) as exc:
                    typer.echo(f"Invalid --connector: {exc}", err=True)
                    raise typer.Exit(code=2) from exc
                connector_map[name] = cfg
        if slash is not None and not slash.startswith("/"):
            typer.echo("--slash must start with '/'", err=True)
            raise typer.Exit(code=2)
        try:
            config = composition.load_config(
                cwd=cwd,
                cli_overrides={
                    "max_turns": max_turns,
                    "max_dollars": max_dollars,
                    "max_wait_seconds": max_wait_seconds,
                    "profile": profile,
                    "model": model,
                    "effort": effort,
                    "preset": preset,
                    "log_level": log_level,
                    "log_chatter": log_chatter,
                    "done_marker": done_marker,
                    "log_file": str(log_file) if log_file else None,
                    "max_buffer_size": max_buffer_size,
                    "auto_model": auto_model,
                    "stream_ui": stream_ui,
                    "permission_mode": permission_mode,
                    "web_search": web_search,
                    "deep_research": deep_research,
                },
            )
        except ValueError as exc:
            typer.echo(f"Invalid configuration: {exc}", err=True)
            raise typer.Exit(code=2) from exc
        structlog_path = log_file or (Path(config.log_file) if config.log_file else None)
        composition.configure_logging(
            log_file=structlog_path,
            level=config.log_level or log_level,
            human_console=not stream_ui,
        )

        try:
            plan = composition.parse_plan_file(plan_file)
        except InvalidPlanError as exc:
            typer.echo(f"Invalid plan file: {exc}", err=True)
            raise typer.Exit(code=1) from exc

        # Combine multiple --append-system-prompt values with blank lines
        combined_append = "\n\n".join(append_system_prompts) if append_system_prompts else None

        live_ui = BufferingStreamUi() if stream_ui else None
        try:
            context = composition.build_runner(
                cwd=cwd,
                config=config,
                log_file=structlog_path,
                plan=plan,
                plan_path=plan_file,
                stream_ui=live_ui,
                attach=attach,
                add_folders=add_folder,
                skills=skills,
                plugins=plugins,
                connectors=connector_map or None,
                from_github=from_github,
                import_issue=import_issue,
                slash=slash,
                run_id=run_id,
                append_system_prompt=combined_append,
                wind_down_at=wind_down_at,
                capabilities=capabilities,
                allow_api_key=allow_api_key,
                strict_mcp=strict_mcp,
                confine_writes=confine_writes,
                no_save_points=no_save_points,
            )
        except CapabilitySnapshotRefused as exc:
            typer.echo(f"{exc}", err=True)
            raise typer.Exit(code=AppliedCapabilities.EXIT_CAPABILITIES_REFUSED) from exc
        except ValueError as exc:
            typer.echo(f"{exc}", err=True)
            raise typer.Exit(code=2) from exc
        except FileExistsError as exc:
            typer.echo(
                f"Run id {run_id!r} already exists; pick another or use `claudeloop resume`.",
                err=True,
            )
            raise typer.Exit(code=2) from exc
        typer.echo(f"Run id: {context.run_id}", err=True)
        typer.echo(f"Trace id: {context.trace_id}", err=True)
        # Only a run that named a document records one; `applied` is then always set.
        applied = context.applied if capabilities is not None else None
        if applied is not None:
            JsonlRunEventSink(
                context.run_dir.events_path, run_id=context.run_id, trace_id=context.trace_id
            ).emit("capabilities.applied", applied.event_payload())
            for notice in applied.notices:
                typer.echo(notice, err=True)

        if stream_ui:
            import asyncio

            def _ui() -> None:
                try:
                    composition.run_stream_ui(
                        events_path=context.run_dir.events_path,
                        follow=True,
                        live_source=live_ui,
                        initial=live_ui.state if live_ui else None,
                    )
                except RuntimeError as exc:
                    typer.echo(str(exc), err=True)

            composition.start_ui_thread(_ui)
            await asyncio.sleep(0)

        try:
            result = await composition.run_from_plan_file(
                context.runner,
                plan_file,
                continue_prompt=continue_prompt or "Continue exactly where you left off.",
                done_marker=config.done_marker,
            )
        except InvalidPlanError as exc:
            typer.echo(f"Invalid plan file: {exc}", err=True)
            raise typer.Exit(code=1) from exc

        RunOutcomeReporter().report(
            result,
            handoff_marker=context.run_dir.root / HandoffMarker.HANDOFF_MARKER_FILENAME,
            stop_summary=context.run_dir.stop_summary_path,
            profile=config.backend.name,
        )
