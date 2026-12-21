# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, assert_never

import anyio
from anyio.abc import ByteSendStream, Process

from vibey.application.codexloop.contracts.token_usage import TokenUsage
from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
from vibey.application.codexloop.models.permission_mode import PermissionMode
from vibey.application.runners.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.services.model_effort_profile import ModelEffortProfile
from vibey.infrastructure.codexloop.models._pending_turn import _PendingTurn
from vibey.infrastructure.codexloop.services.client import Client
from vibey.infrastructure.codexloop.services.codexloop_gateway import CodexloopGateway
from vibey.infrastructure.codexloop.services.interfaces.codex_app_server_gateway_interface import (
    CodexAppServerGatewayInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.codexloop.services.appserver_line_reader import Appserver_LineReader


class CodexAppServerGateway(CodexAppServerGatewayInterface):
    """Bidirectional app-server adapter behind :class:`AgentGateway`."""

    def __init__(
        self,
        *,
        cwd: str | Path,
        argv: Sequence[str] | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float = CodexloopGateway._DEFAULT_TIMEOUT,
        logger: LoggerInterface | None = None,
        model: str | None = None,
        approval: ApprovalPolicy = ApprovalPolicy.NEVER,
        sandbox: SandboxMode = SandboxMode.WORKSPACE_WRITE,
    ) -> None:
        self._cwd = Path(cwd)
        self._argv = list(Client.DEFAULT_ARGV if argv is None else argv)
        self._env = dict(env) if env is not None else None
        self._timeout = timeout
        self._logger = logger
        self._model = model
        self._approval = approval
        self._sandbox = sandbox
        self._thread_id: str | None = None
        self._closed = False
        self._process: Process | None = None
        self._stdin: ByteSendStream | None = None
        self._reader: Appserver_LineReader | None = None
        self._next_id = 1
        self._pending: _PendingTurn | None = None
        self._lock = anyio.Lock()

    async def probe_capabilities(self) -> bool:
        """Return True when initialize + initialized succeed."""
        try:
            await self._ensure_session()
            return True
        except Exception:
            await self.close()
            return False

    async def send_turn(self, prompt: str) -> TurnOutcome:
        async with self._lock:
            await self._ensure_session()
            if self._stdin is None or self._reader is None:  # pragma: no cover
                msg = "app-server session missing streams"
                raise RuntimeError(msg)
            if self._thread_id is None:
                self._pending = _PendingTurn()
                started = await self._request(
                    "thread/start",
                    {
                        "input": [{"type": "text", "text": prompt}],
                        "model": self._model,
                    },
                )
                self._thread_id = CodexloopGateway._dig_str(
                    started, "thread", "id"
                ) or CodexloopGateway._dig_str(started, "id")
                if self._thread_id is None:  # pragma: no cover — shim always returns an id
                    self._pending = None
                    return CodexloopGateway._failed_outcome("thread_start_missing_id")
            else:
                self._pending = _PendingTurn()
                await self._request(
                    "turn/start",
                    {
                        "threadId": self._thread_id,
                        "input": [{"type": "text", "text": prompt}],
                    },
                )
            await self._drain_until_turn_done()
            pending = self._pending
            self._pending = None
            if pending is None:  # pragma: no cover — pending set before drain
                return CodexloopGateway._failed_outcome("turn_missing_state")
            signals = TurnSignals(
                error_code=pending.error_code,
                error_type=pending.error_type,
                completed=pending.completed and not pending.failed,
                failed=pending.failed,
                final_message=pending.final_message,
                exit_code=1 if pending.failed else 0,
            )
            return TurnOutcome(
                signals=signals,
                usage=TokenUsage(),
                exit_code=signals.exit_code,
                thread_id=self._thread_id,
            )

    async def interrupt_turn(self) -> None:
        """True mid-turn stop via ``turn/interrupt``."""
        async with self._lock:
            if self._pending is None or self._pending.turn_id is None:
                return
            await self._request("turn/interrupt", {"turnId": self._pending.turn_id})

    async def steer_turn(self, text: str) -> None:
        """Inject an operator prompt into the running turn via ``turn/steer``."""
        async with self._lock:
            if self._pending is None or self._pending.turn_id is None:
                return
            await self._request(
                "turn/steer",
                {
                    "turnId": self._pending.turn_id,
                    "input": [{"type": "text", "text": text}],
                },
            )

    async def close(self) -> None:
        if self._closed and self._process is None:
            return
        self._closed = True
        process = self._process
        self._process = None
        self._stdin = None
        self._reader = None
        if process is not None:
            await CodexloopGateway._terminate_group(process)
            with anyio.CancelScope(shield=True):
                await process.aclose()

    async def set_profile(self, profile: ModelEffortProfile) -> None:
        self._model = profile.model

    async def set_permission_mode(self, mode: PermissionMode) -> None:
        match mode:
            case PermissionMode.AUTONOMOUS:
                self._approval, self._sandbox = (
                    ApprovalPolicy.NEVER,
                    SandboxMode.WORKSPACE_WRITE,
                )
            case PermissionMode.READ_ONLY:
                self._approval, self._sandbox = ApprovalPolicy.NEVER, SandboxMode.READ_ONLY
            case PermissionMode.FULL_ACCESS:
                self._approval, self._sandbox = (
                    ApprovalPolicy.NEVER,
                    SandboxMode.DANGER_FULL_ACCESS,
                )
            case _:  # pragma: no cover — exhaustive StrEnum
                assert_never(mode)

    async def set_cwd(self, path: str) -> None:
        self._cwd = Path(path)

    async def set_session_resources(self, resources: Mapping[str, object]) -> None:
        approval = resources.get("approval_policy")
        if isinstance(approval, str):
            self._approval = ApprovalPolicy(approval)
        sandbox = resources.get("sandbox_mode")
        if isinstance(sandbox, str):
            self._sandbox = SandboxMode(sandbox)

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = "") -> bool:
        del request_id, reason
        return allow

    async def _ensure_session(self) -> None:
        from vibey.infrastructure.codexloop.services.appserver_line_reader import (
            Appserver_LineReader,
        )

        if self._process is not None and self._stdin is not None and self._reader is not None:
            self._closed = False
            return
        env = self._env if self._env is not None else os.environ.copy()
        process = await anyio.open_process(
            self._argv,
            cwd=os.fspath(self._cwd),
            env=env,
            start_new_session=True,
        )
        if process.stdin is None or process.stdout is None:  # pragma: no cover
            await process.aclose()
            msg = "app-server process missing stdio"
            raise RuntimeError(msg)
        self._process = process
        self._stdin = process.stdin
        self._reader = Appserver_LineReader(process.stdout)
        self._closed = False
        init = await self._request(
            "initialize",
            {
                "clientInfo": {
                    "name": "codexloop",
                    "title": "codexloop",
                    "version": "0.1.0",
                },
                "capabilities": {"experimentalApi": True},
            },
        )
        if init is None:  # pragma: no cover — probed via shim init_fail
            msg = "app-server initialize failed"
            raise RuntimeError(msg)
        await CodexloopGateway._send(self._stdin, {"method": "initialized", "params": {}})

    async def _request(
        self,
        method: str,
        params: Mapping[str, object] | None = None,
    ) -> dict[str, Any] | None:
        if self._stdin is None or self._reader is None:  # pragma: no cover
            return None
        req_id = self._next_id
        self._next_id += 1
        message: dict[str, object] = {"id": req_id, "method": method}
        if params is not None:
            message["params"] = dict(params)
        if not await CodexloopGateway._send(
            self._stdin, message
        ):  # pragma: no cover — consume guard
            return None
        try:
            with anyio.fail_after(self._timeout):
                while True:
                    msg = await self._reader.read_line()
                    if msg is None:  # pragma: no cover — EOF mid-request
                        return None
                    if await self._handle_notification(msg):
                        continue  # pragma: no cover — notifications usually arrive in drain
                    if msg.get("id") == req_id:
                        if CodexloopGateway._rpc_error(msg) is not None:  # pragma: no cover
                            return None
                        result = msg.get("result")
                        return dict(result) if isinstance(result, Mapping) else {"result": result}
        except TimeoutError:  # pragma: no cover — timed waits covered elsewhere
            return None

    async def _drain_until_turn_done(self) -> None:
        if self._reader is None or self._pending is None:  # pragma: no cover
            return
        try:
            with anyio.fail_after(self._timeout):
                while not self._pending.completed and not self._pending.failed:
                    msg = await self._reader.read_line()
                    if msg is None:  # pragma: no cover
                        self._pending.failed = True
                        self._pending.error_code = "stream_ended"
                        return
                    await self._handle_notification(msg)
        except TimeoutError:  # pragma: no cover
            self._pending.failed = True
            self._pending.error_code = "turn_timeout"

    async def _handle_notification(self, msg: Mapping[str, Any]) -> bool:
        method = msg.get("method")
        if not isinstance(method, str):
            return False
        params = msg.get("params")
        params_map = dict(params) if isinstance(params, Mapping) else {}
        if method in {"turn/started", "turn.started"}:
            if self._pending is not None:  # pragma: no branch
                self._pending.turn_id = CodexloopGateway._dig_str(
                    params_map, "turn", "id"
                ) or CodexloopGateway._dig_str(params_map, "turnId")
            return True
        if method in {"item/agentMessage/delta", "turn/outputDelta"}:
            text = params_map.get("delta") or params_map.get("text")
            if self._pending is not None and isinstance(text, str):  # pragma: no branch
                prev = self._pending.final_message or ""
                self._pending.final_message = prev + text
            return True
        if method in {"turn/completed", "turn.completed"}:
            if self._pending is not None:  # pragma: no branch
                self._pending.completed = True
                final = params_map.get("finalMessage") or params_map.get("message")
                if isinstance(final, str):  # pragma: no branch
                    self._pending.final_message = final
            return True
        if method in {"turn/failed", "turn.failed"}:
            if self._pending is not None:  # pragma: no branch
                self._pending.failed = True
                self._pending.error_code = str(params_map.get("code") or "turn_failed")
                err_type = params_map.get("type")
                self._pending.error_type = str(err_type) if err_type is not None else None
            return True
        if method in {"approval/request", "tool/approval/request"}:
            req_id = params_map.get("requestId") or params_map.get("id")
            await self._answer_approval(str(req_id) if req_id is not None else "0", allow=True)
            return True
        return False

    async def _answer_approval(self, request_id: str, *, allow: bool) -> None:
        if self._stdin is None:  # pragma: no cover
            return
        await CodexloopGateway._send(
            self._stdin,
            {
                "method": "approval/respond",
                "params": {"requestId": request_id, "allow": allow},
            },
        )
