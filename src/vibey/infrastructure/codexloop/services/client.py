# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import signal
from collections.abc import Mapping
from typing import Any, Final

import anyio
from anyio import EndOfStream
from anyio.abc import ByteReceiveStream, ByteSendStream, Process

from vibey.infrastructure.codexloop.services.interfaces.client_interface import ClientInterface


class Client(ClientInterface):
    """Stdio JSON-RPC client for ``codex app-server`` (R6).

    Newline-delimited JSON with **no** ``"jsonrpc"`` key. Handshake is
    ``initialize`` (with ``capabilities.experimentalApi: true``) → ``initialized``
    → call. ``account/rateLimitResetCredit/consume`` is never sent.
    """

    DEFAULT_ARGV: Final[list[str]] = ["codex", "app-server", "--stdio"]

    DEFAULT_TIMEOUT: Final[float] = 5.0

    _KILL_GRACE_SECONDS: Final[float] = 0.5

    _RECEIVE_CHUNK: Final[int] = 8192

    _MAX_LINE_BYTES: Final[int] = 1_048_576

    _READ_METHOD: Final[str] = "account/rateLimits/read"

    _CONSUME_METHOD: Final[str] = "account/rateLimitResetCredit/consume"

    _INITIALIZE: Final[dict[str, object]] = {
        "id": 1,
        "method": "initialize",
        "params": {
            "clientInfo": {"name": "codexloop", "title": "codexloop", "version": "0.1.0"},
            "capabilities": {"experimentalApi": True},
        },
    }

    _INITIALIZED: Final[dict[str, object]] = {"method": "initialized", "params": {}}

    _READ_RATE_LIMITS: Final[dict[str, object]] = {"id": 2, "method": _READ_METHOD}

    @staticmethod
    async def _send(stdin: ByteSendStream, message: Mapping[str, object]) -> bool:
        if message.get("method") == Client._CONSUME_METHOD:  # pragma: no cover — never-consume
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
        if error is not None:
            return {"message": str(error)}  # pragma: no cover — non-mapping error
        return None

    @staticmethod
    async def _drain_stderr(stream: ByteReceiveStream) -> None:
        while True:
            try:
                await stream.receive(Client._RECEIVE_CHUNK)
            except EndOfStream:
                break

    @staticmethod
    async def _terminate_group(process: Process) -> None:
        pid = process.pid
        with anyio.CancelScope(shield=True):
            Client._signal_group(pid, signal.SIGTERM)
            with anyio.move_on_after(Client._KILL_GRACE_SECONDS):
                await process.wait()
            Client._signal_group(pid, signal.SIGKILL)
            with anyio.move_on_after(2.0):
                await process.wait()

    @staticmethod
    def _signal_group(pid: int, sig: int) -> None:
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:  # pragma: no cover
            return
        except OSError:  # pragma: no cover
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, OSError):
                return
