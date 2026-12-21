# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio
from anyio.abc import ByteSendStream, Process

from vibey.application.runners.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.infrastructure.codexloop.services._line_reader import _LineReader
from vibey.infrastructure.codexloop.services.client import Client
from vibey.infrastructure.codexloop.services.interfaces.app_server_client_interface import (
    AppServerClientInterface,
)
from vibey.infrastructure.codexloop.services.ratelimits import Ratelimits


class AppServerClient(AppServerClientInterface):
    """One-shot stdio session: handshake, ``read_rate_limits``, then teardown."""

    def __init__(
        self,
        *,
        argv: Sequence[str] | None = None,
        cwd: str | Path | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float = Client.DEFAULT_TIMEOUT,
        logger: LoggerInterface | None = None,
        now: datetime | None = None,
    ) -> None:
        self._argv = list(Client.DEFAULT_ARGV if argv is None else argv)
        self._cwd = Path.cwd() if cwd is None else Path(cwd)
        self._env = dict(env) if env is not None else None
        self._timeout = timeout
        self._logger = logger
        self._now = now

    async def read_rate_limits(self) -> PlanWindows | None:
        """Return plan windows, or ``None`` on any failure. Never raises."""
        try:
            return await self._read_rate_limits()
        except Exception:  # pragma: no cover — best-effort probe
            return None

    async def _read_rate_limits(self) -> PlanWindows | None:
        env = self._env if self._env is not None else os.environ.copy()
        try:
            process = await anyio.open_process(
                self._argv,
                cwd=os.fspath(self._cwd),
                env=env,
                start_new_session=True,
            )
        except OSError:  # pragma: no cover — spawn failure
            return None
        try:
            return await self._exchange(process)
        finally:
            await Client._terminate_group(process)
            with anyio.CancelScope(shield=True):
                await process.aclose()

    async def _exchange(self, process: Process) -> PlanWindows | None:
        stdin = process.stdin
        stdout = process.stdout
        if stdin is None or stdout is None:  # pragma: no cover
            return None
        reader = _LineReader(stdout)
        windows: PlanWindows | None = None
        async with anyio.create_task_group() as tg:
            if process.stderr is not None:  # pragma: no branch
                tg.start_soon(Client._drain_stderr, process.stderr)
            try:
                windows = await self._session(stdin, reader)
            finally:
                tg.cancel_scope.cancel()
        return windows

    async def _session(self, stdin: ByteSendStream, reader: _LineReader) -> PlanWindows | None:
        init = await self._request(stdin, reader, dict(Client._INITIALIZE), request_id=1)
        if init is None or Client._rpc_error(init) is not None:
            return None
        await Client._send(stdin, dict(Client._INITIALIZED))
        response = await self._request(stdin, reader, dict(Client._READ_RATE_LIMITS), request_id=2)
        if response is None:
            return None
        error = Client._rpc_error(response)
        if error is not None:
            self._warn_missing_capability(error)
            return None
        result = response.get("result")
        now = self._now if self._now is not None else datetime.now(UTC)
        return Ratelimits.plan_windows_from_rpc(result, now=now)

    async def _request(
        self,
        stdin: ByteSendStream,
        reader: _LineReader,
        message: Mapping[str, object],
        *,
        request_id: int,
    ) -> dict[str, Any] | None:
        if not await Client._send(stdin, message):  # pragma: no cover — consume guard
            return None
        try:
            with anyio.fail_after(self._timeout):
                return await reader.read_matching(request_id)
        except TimeoutError:  # pragma: no cover
            return None

    def _warn_missing_capability(self, error: Mapping[str, object]) -> None:
        raw = error.get("message")
        text = raw if isinstance(raw, str) else ""
        if "experimentalapi" not in text.lower():
            return
        if self._logger is None:  # pragma: no cover
            return
        self._logger.warning("appserver_missing_capability", error=text)
