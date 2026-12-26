# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import platform
import sys
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, TextIO

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.repositories.interfaces.measurement_log_interface import (
    MeasurementLogInterface,
)
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.command_meter_interface import (
    CommandMeterInterface,
)


class CommandMeter(CommandMeterInterface):
    """Times one delivery command and appends one `vibey.measurement/1` to the log (8.g).

    A log that cannot be written is said aloud and never changes the command's result: a
    delivery command does not fail because its measurement could not be kept (7.c).
    """

    MEASURED_COMMANDS: Final = frozenset(
        {"merge-train", "local-review", "pr-automation", "promote"}
    )
    MEASURE_LOG_ENV: Final = "VIBEY_MEASURE_LOG"

    def __init__(
        self,
        *,
        path: Path,
        log: MeasurementLogInterface | None = None,
        now: Callable[[], datetime] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        ids: Callable[[], str] | None = None,
        instance: str = "",
        stderr: TextIO | None = None,
    ) -> None:
        self.path = path
        self._log = log or MeasurementLog()
        self._now = now or (lambda: datetime.now(UTC))
        self._monotonic = monotonic
        self._ids = ids or (lambda: str(uuid.uuid4()))
        self._instance = instance
        self._stderr = stderr

    @classmethod
    def for_repository(
        cls,
        cfg: GhConfig,
        environ: Mapping[str, str] = os.environ,
        *,
        root: Path | None = None,
    ) -> CommandMeter:
        """The meter for this checkout: `VIBEY_MEASURE_LOG`, else `[measure] log`."""
        path = Path(environ.get(cls.MEASURE_LOG_ENV) or cfg.measurement_log)
        if not path.is_absolute():
            path = (root or InfrastructureGhConfig.find_root()) / path
        return cls(path=path, instance=platform.node())

    def run(self, command: str, action: str | None, call: Callable[[], int]) -> int:
        name = f"vibey-gh.{command}" + (f".{action}" if action else "")
        started, start = self._now(), self._monotonic()
        outcome, detail = "failed", ""
        try:
            code = call()
            outcome, detail = ("ok" if code == 0 else "failed"), f"exit {code}"
            return code
        except KeyboardInterrupt:
            outcome, detail = "cancelled", "interrupted"
            raise
        except SystemExit as exc:
            outcome, detail = ("ok" if exc.code in (0, None) else "failed"), f"exit {exc.code}"
            raise
        except BaseException as exc:
            detail = f"{type(exc).__name__}: {exc}"[:500]
            raise
        finally:
            self._record(name, outcome, detail, started, start)

    def _record(
        self, name: str, outcome: str, detail: str, started: datetime, start: float
    ) -> None:
        payload: dict[str, object] = {
            "schema": MeasurementLog.MEASUREMENT_SCHEMA,
            "measurement_id": self._ids(),
            "subject": {"kind": "lane", "name": name},
            "instance": self._instance,
            "outcome": outcome,
            "started_at": started.isoformat(),
            "ended_at": self._now().isoformat(),
            "readings": {"latency_seconds": max(0.0, self._monotonic() - start)},
            "detail": detail,
            "causation_id": None,
        }
        try:
            self._log.append(payload, self.path)
        except (OSError, ValueError) as exc:
            print(f"vibey-gh: measurement not recorded: {exc}", file=self._stderr or sys.stderr)
