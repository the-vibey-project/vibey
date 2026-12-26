# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Coverage gates run inside the run, against its private data (issue #454, ADR-0045
section 8)."""

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.services.interfaces.coverage_gate_interface import CoverageGateInterface
from vibey.infrastructure.engine.services.interfaces.coverage_gates_interface import (
    CoverageGatesInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper


class CoverageGates(CoverageGatesInterface):
    """One `coverage report --fail-under` per gate, in order, each bounded."""

    def __init__(
        self,
        *,
        coverage_command: tuple[str, ...],
        output_cap: int = 16384,
        timeout_seconds: float = 300.0,
        reaper: ProcessReaperInterface | None = None,
    ) -> None:
        self._command = coverage_command
        self._output_cap = output_cap
        self._timeout_seconds = timeout_seconds
        self._reaper = reaper or ProcessReaper(event="coverage_report_not_reaped")

    async def check(
        self,
        *,
        cwd: Path,
        data_file: Path,
        gates: Sequence[CoverageGateInterface],
        env: Mapping[str, str],
    ) -> tuple[GateReport, ...]:
        if not data_file.exists():
            missing = f"no coverage data at {data_file}"
            return tuple(
                GateReport(gate.include, gate.fail_under, False, -1, missing) for gate in gates
            )
        return tuple([await self._report(cwd, data_file, gate, env) for gate in gates])

    async def _report(
        self, cwd: Path, data_file: Path, gate: CoverageGateInterface, env: Mapping[str, str]
    ) -> GateReport:
        process = await asyncio.create_subprocess_exec(
            *self._command,
            "report",
            f"--data-file={data_file}",
            f"--include={gate.include}",
            f"--fail-under={gate.fail_under}",
            cwd=str(cwd),
            env=dict(env),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            output, _ = await asyncio.wait_for(process.communicate(), self._timeout_seconds)
        except TimeoutError:
            await self._reaper.kill_and_reap(process)
            late = f"coverage report exceeded {self._timeout_seconds:g}s"
            return GateReport(gate.include, gate.fail_under, False, -1, late)
        except BaseException:
            await self._reaper.kill_and_reap(process)
            raise
        code = -1 if process.returncode is None else process.returncode
        text = output.decode("utf-8", errors="replace")[-self._output_cap :]
        return GateReport(gate.include, gate.fail_under, code == 0, code, text)
