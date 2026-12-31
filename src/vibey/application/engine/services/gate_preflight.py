# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Find a verification command that cannot start before anything is spent building for it."""

import shlex
from collections.abc import Mapping
from pathlib import Path

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.services.interfaces.gate_preflight_interface import (
    GatePreflightInterface,
)
from vibey.application.engine.services.interfaces.gate_programs_interface import (
    GateProgramsInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.unstartable_gate_interface import (
    UnstartableGateInterface,
)
from vibey.application.engine.services.unstartable_gate import UnstartableGate
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.gate_program import GateProgram


class GatePreflight(GatePreflightInterface):
    def __init__(
        self,
        *,
        programs: GateProgramsInterface,
        jobs: JobRepositoryInterface,
        checkout: Path,
        gate: UnstartableGateInterface | None = None,
    ) -> None:
        self._programs = programs
        self._jobs = jobs
        self._checkout = checkout
        self._gate = UnstartableGate() if gate is None else gate

    async def check(self, job: JobRecord) -> HumanGateRequest | None:
        unstarted = await self.missing(job)
        return self._gate.request(unstarted) if unstarted else None

    async def missing(self, job: JobRecord) -> tuple[UnstartedCommand, ...]:
        planned = await self._planned(job)
        if not planned:
            return ()
        missing = set(
            self._programs.unresolved(tuple(dict.fromkeys(program for _, _, program in planned)))
        )
        return tuple(
            UnstartedCommand(
                subject=f"work item {item!r}",
                command=command,
                program=program,
                directory=f"its worktree of {self._checkout}",
                reason="not found on the gate's PATH",
            )
            for item, command, program in planned
            if program in missing
        )

    async def _planned(self, job: JobRecord) -> list[tuple[str, str, str]]:
        """(work item, command, program) for every command still to be run this cycle whose
        program can be looked up now. A path inside the checkout may not exist yet."""
        records = await self._jobs.list_for_cycle(
            job.project_id, cycle=job.cycle, kind="build.implement"
        )
        planned: dict[tuple[str, str], str] = {}
        for record in records:
            if record.state in (JobState.SUCCEEDED, JobState.CANCELLED):
                continue
            verification = record.payload.get("verification", {})
            commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()
            if not isinstance(commands, (list, tuple)):
                continue
            for command in commands:
                program = self._program(str(command))
                if program is not None:
                    planned.setdefault((str(record.work_item_id), str(command)), program)
        return [(item, command, program) for (item, command), program in planned.items()]

    def _program(self, command: str) -> str | None:
        try:
            words = shlex.split(command)
        except ValueError:
            return None  # the gate itself will say what is wrong with it
        if not words:
            return None
        program = words[0]
        relative_path = "/" in program and not program.startswith("/")
        if relative_path or GateProgram.is_inside(program, str(self._checkout)):
            return None
        return program
