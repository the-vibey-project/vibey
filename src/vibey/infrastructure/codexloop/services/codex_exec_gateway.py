# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import assert_never

from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
from vibey.application.codexloop.models.permission_mode import PermissionMode
from vibey.application.codexloop.services.interfaces.run_event_sink_interface import (
    RunEventSinkInterface,
)
from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.services.model_effort_profile import ModelEffortProfile
from vibey.infrastructure.codexloop.models.thread_started import ThreadStarted
from vibey.infrastructure.codexloop.services.events import Events
from vibey.infrastructure.codexloop.services.exec_opts import ExecOpts
from vibey.infrastructure.codexloop.services.gateway_support import GatewaySupport
from vibey.infrastructure.codexloop.services.interfaces.codex_exec_gateway_interface import (
    CodexExecGatewayInterface,
)
from vibey.infrastructure.codexloop.services.interfaces.run_codex_interface import RunCodexInterface
from vibey.infrastructure.codexloop.services.jsonl_parser import JsonlParser
from vibey.infrastructure.codexloop.services.process_support import ProcessSupport
from vibey.infrastructure.codexloop.services.schema import Schema
from vibey.infrastructure.codexloop.services.translate import Translate


class CodexExecGateway(CodexExecGatewayInterface):
    """One-shot ``codex exec`` / ``codex exec resume <thread_id>`` session.

    Records ``thread_id`` from the first ``thread.started`` event and resumes by
    that id thereafter — never ``--last``.
    """

    def __init__(
        self,
        *,
        cwd: str | Path,
        env: Mapping[str, str] | None = None,
        opts: ExecOpts | None = None,
        now: datetime | None = None,
        run_codex: RunCodexInterface | None = None,
        timeout: float = GatewaySupport._DEFAULT_TIMEOUT_S,
        max_line_bytes: int = GatewaySupport._DEFAULT_MAX_LINE_BYTES,
        event_sink: RunEventSinkInterface | None = None,
    ) -> None:
        self._cwd = Path(cwd)
        self._env = dict(env) if env is not None else None
        self._opts = opts if opts is not None else ExecOpts(prompt="")
        self._now = now
        self._run_codex = run_codex if run_codex is not None else ProcessSupport.run_codex
        self._timeout = timeout
        self._max_line_bytes = max_line_bytes
        self._event_sink = event_sink
        self._thread_id: str | None = None
        self._closed = False

    async def send_turn(self, prompt: str) -> TurnOutcome:
        control = self._cwd / ".codexloop"
        control.mkdir(parents=True, exist_ok=True)
        schema_path = Schema.write_output_schema(control / "completion.schema.json")
        last_message_path = control / "last-message.json"
        if last_message_path.exists():
            last_message_path.unlink()
        opts = replace(
            self._opts,
            prompt=prompt,
            output_schema=str(schema_path),
            output_last_message=str(last_message_path),
        )
        if self._thread_id is None:
            argv = ExecOpts.build_exec_argv(opts)
        else:
            argv = ExecOpts.build_resume_argv(self._thread_id, opts)
        env = self._env if self._env is not None else os.environ.copy()
        result = await self._run_codex(
            argv,
            cwd=self._cwd,
            env=env,
            timeout=self._timeout,
            max_line_bytes=self._max_line_bytes,
        )
        events = self._parse_lines(result.stdout_lines)
        self._emit_events(events)
        self._record_thread_id(events)
        signals = Translate.to_turn_signals(
            events,
            exit_code=result.exit_code,
            stderr_tail=result.stderr_tail,
            now=self._now if self._now is not None else datetime.now(UTC),
        )
        structured = GatewaySupport._read_structured(last_message_path)
        if structured is not None:
            signals = replace(signals, structured_output=structured)
        return TurnOutcome(
            signals=signals,
            usage=GatewaySupport._token_usage(signals.usage),
            exit_code=result.exit_code,
            thread_id=self._thread_id,
        )

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True

    async def set_profile(self, profile: ModelEffortProfile) -> None:
        self._opts = replace(self._opts, model=profile.model, effort=profile.effort)

    async def set_permission_mode(self, mode: PermissionMode) -> None:
        match mode:
            case PermissionMode.AUTONOMOUS:
                approval, sandbox = ApprovalPolicy.NEVER, SandboxMode.WORKSPACE_WRITE
            case PermissionMode.READ_ONLY:
                approval, sandbox = ApprovalPolicy.NEVER, SandboxMode.READ_ONLY
            case PermissionMode.FULL_ACCESS:
                approval, sandbox = ApprovalPolicy.NEVER, SandboxMode.DANGER_FULL_ACCESS
            case _:  # pragma: no cover — exhaustive StrEnum
                assert_never(mode)
        self._opts = replace(self._opts, approval=approval, sandbox=sandbox)

    async def set_cwd(self, path: str) -> None:
        self._cwd = Path(path)

    async def set_session_resources(self, resources: Mapping[str, object]) -> None:
        updates: dict[str, object] = {}
        add_dirs = resources.get("add_dirs")
        if isinstance(add_dirs, list | tuple) and all(isinstance(item, str) for item in add_dirs):
            updates["add_dirs"] = tuple(add_dirs)
        approval = resources.get("approval_policy")
        if isinstance(approval, str):
            updates["approval"] = ApprovalPolicy(approval)
        sandbox = resources.get("sandbox_mode")
        if isinstance(sandbox, str):
            updates["sandbox"] = SandboxMode(sandbox)
        if updates:
            self._opts = replace(self._opts, **updates)  # type: ignore[arg-type]

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = "") -> bool:
        _ = request_id, reason
        return allow

    def _parse_lines(self, lines: Sequence[str]) -> list[Events.CodexEvent | None]:
        parser = JsonlParser(now=self._now if self._now is not None else datetime.now(UTC))
        return [parser.parse_line(line) for line in lines]

    def _emit_events(self, events: Sequence[Events.CodexEvent | None]) -> None:
        """Emit each parsed event to the sink if one was provided.

        Emits only the raw codex exec --json vocabulary (thread.started, turn.started,
        turn.completed, item.started, item.completed, rate_limits.updated, error).
        No wrapper-level boundary events (run.started, run.finished) are added here;
        those would require threading the sink through AutonomousRunner, and vibey
        already detects run boundaries from meta.json status flips.
        """
        if self._event_sink is None:
            return
        for event in events:
            if event is None:
                continue
            self._event_sink.emit(GatewaySupport._event_to_dict(event))

    def _record_thread_id(self, events: Sequence[Events.CodexEvent | None]) -> None:
        if self._thread_id is not None:
            return
        for event in events:
            if isinstance(event, ThreadStarted) and event.thread_id:
                self._thread_id = event.thread_id
                return
