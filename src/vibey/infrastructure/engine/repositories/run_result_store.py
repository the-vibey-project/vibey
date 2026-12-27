# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run's result, written atomically beside its diagnostics (ADR-0046 §3).

A redelivered request whose result was persisted is answered from that file and never run
again, so the file is either absent or whole: it is written to a temporary name in the same
directory, flushed to disk, and renamed over the target.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from uuid import UUID

import structlog

from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.infrastructure.engine.repositories.interfaces.run_result_store_interface import (
    RunResultStoreInterface,
)


class RunResultStore(RunResultStoreInterface):
    """Results under `<cwd>/.vibey/diagnostics/<run_id>.result.json`."""

    def __init__(
        self,
        codec: RunProtocolCodecInterface | None = None,
        *,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._codec = codec if codec is not None else RunProtocolCodec()
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    def path(self, cwd: str, run_id: UUID) -> Path:
        return Path(cwd) / ".vibey" / "diagnostics" / f"{run_id}.result.json"

    def write(self, cwd: str, result: RunResult) -> None:
        target = self.path(cwd, result.run_id)
        body = self._codec.to_bytes(result)
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temp = tempfile.mkstemp(
            prefix=f".{result.run_id}.", suffix=".tmp", dir=target.parent
        )
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(body)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, target)
        except BaseException:
            # The temporary file never outlives a failed write, even a cancelled one.
            Path(temp).unlink(missing_ok=True)
            raise

    def read(self, cwd: str, run_id: UUID) -> RunResult | None:
        target = self.path(cwd, run_id)
        try:
            body = target.read_bytes()
        except FileNotFoundError:
            return None
        try:
            message = self._codec.from_bytes(body)
        except MalformedRunMessage as exc:
            self._log.warning("run_result_unreadable", path=str(target), error=str(exc))
            return None
        if not isinstance(message, RunResult) or message.run_id != run_id:
            self._log.warning(
                "run_result_unreadable",
                path=str(target),
                error=f"not the result of run {run_id}",
            )
            return None
        return message
