# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import signal
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import anyio
from anyio.abc import ByteSendStream, Process

from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.infrastructure.codexloop.services.interfaces.codexloop_gateway_interface import (
    CodexloopGatewayInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.codexloop.services.codex_app_server_gateway import (
        CodexAppServerGateway,
    )


class CodexloopGateway(CodexloopGatewayInterface):
    """Long-lived ``codex app-server`` session implementing :class:`AgentGateway`.

    Optional second transport (R10 / ADR 0009). Speaks newline-delimited JSON-RPC
    without a ``"jsonrpc"`` key. Auto-answers approval requests. Mid-turn stop and
    steer use ``turn/interrupt`` / ``turn/steer``.

    The fake shim under ``tests/shim/fake_appserver.py`` defines the contract this
    adapter is tested against. Live ``codex app-server`` remains experimental; when
    capability probing fails, bootstrap falls back to exec.
    """

    _KILL_GRACE_SECONDS: Final[float] = 0.5

    _RECEIVE_CHUNK: Final[int] = 8192

    _MAX_LINE_BYTES: Final[int] = 1_048_576

    _DEFAULT_TIMEOUT: Final[float] = 30.0

    _CONSUME_METHOD: Final[str] = "account/rateLimitResetCredit/consume"

    @staticmethod
    def _failed_outcome(code: str) -> TurnOutcome:  # pragma: no cover — defensive helper
        return TurnOutcome(
            signals=TurnSignals(failed=True, error_code=code, exit_code=1),
            exit_code=1,
        )

    @staticmethod
    def _dig_str(obj: Mapping[str, Any] | None, *keys: str) -> str | None:
        cur: Any = obj
        for key in keys:
            if not isinstance(cur, Mapping):
                return None
            cur = cur.get(key)
        return cur if isinstance(cur, str) else None

    @staticmethod
    async def _send(stdin: ByteSendStream, message: Mapping[str, object]) -> bool:
        if (
            message.get("method") == CodexloopGateway._CONSUME_METHOD
        ):  # pragma: no cover — never-consume guard
            return False
        payload = dict(message)
        payload.pop("jsonrpc", None)
        line = json.dumps(payload, separators=(",", ":")).encode("utf-8") + b"\n"
        await stdin.send(line)
        return True

    @staticmethod
    def _rpc_error(response: Mapping[str, Any]) -> Mapping[str, object] | None:
        error = response.get("error")
        if isinstance(error, Mapping):
            return dict(error)
        if error is not None:  # pragma: no cover — non-mapping error payloads
            return {"message": str(error)}
        return None

    @staticmethod
    async def _terminate_group(
        process: Process,
    ) -> None:  # pragma: no cover — process teardown races
        pid = process.pid
        with anyio.CancelScope(shield=True):
            CodexloopGateway._signal_group(pid, signal.SIGTERM)
            with anyio.move_on_after(CodexloopGateway._KILL_GRACE_SECONDS):
                await process.wait()
            CodexloopGateway._signal_group(pid, signal.SIGKILL)
            with anyio.move_on_after(2.0):
                await process.wait()

    @staticmethod
    def _signal_group(pid: int, sig: int) -> None:
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:  # pragma: no cover — race with process exit
            return
        except OSError:  # pragma: no cover — fallback when killpg unsupported
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, OSError):
                return

    @staticmethod
    async def probe_app_server_transport(
        *,
        cwd: Path,
        argv: Sequence[str] | None = None,
        env: Mapping[str, str] | None = None,
    ) -> tuple[CodexAppServerGateway | None, str | None]:
        """Capability probe. Returns ``(gateway, None)`` or ``(None, reason)``."""
        from vibey.infrastructure.codexloop.services.codex_app_server_gateway import (
            CodexAppServerGateway,
        )

        gateway = CodexAppServerGateway(cwd=cwd, argv=argv, env=env, timeout=5.0)
        ok = await gateway.probe_capabilities()
        if ok:
            return gateway, None
        return None, "app-server initialize failed; falling back to exec"
