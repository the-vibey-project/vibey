# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.services.interfaces.unstartable_gate_interface import (
    UnstartableGateInterface,
)
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.job import Job


class UnstartableGate(UnstartableGateInterface):
    """The request a `gate_command_unstartable` gate carries. Stateless."""

    def request(self, commands: Sequence[UnstartedCommand]) -> HumanGateRequest:
        listed = "\n".join(
            f"- {command.subject}: `{command.command}` -- could not start "
            + (f"{command.program!r} " if command.program else "")
            + f"in {command.directory} ({command.reason})"
            for command in commands
        )
        # No program named means the directory to run in was not there.
        remedy = (
            "Install the program on the worker's PATH (restart the worker if you change "
            "PATH itself), make it executable, or change the command where it is declared."
            if any(command.program for command in commands)
            else "Restore the directory, or cancel the job if its work is already integrated."
        )
        return HumanGateRequest(
            kind=Job.UNSTARTABLE_GATE_KIND,
            prompt=(
                "a gate command cannot start, so nothing was tested and no repair was "
                f"bought:\n{listed}\n"
                f"No code change can fix this. {remedy} Then answer "
                f"--choice {Defect.DEFECT_REQUEUE} to run this job again, or "
                f"--choice {Defect.DEFECT_ABANDON} to cancel it (work that depends on it "
                "will not run)."
            ),
            options=Defect.DEFECT_OPTIONS,
        )

    def services_request(self, directory: str, detail: str) -> HumanGateRequest:
        return HumanGateRequest(
            kind=Job.UNSTARTABLE_GATE_KIND,
            prompt=(
                f"`[gates] services_up` / `services_health` failed for {directory}, so nothing "
                f"was tested and no repair was bought:\n{detail.strip()[-1500:]}\n"
                "Fix the service or the command in `[gates]`, then answer "
                f"--choice {Defect.DEFECT_REQUEUE} to run this job again, or "
                f"--choice {Defect.DEFECT_ABANDON} to cancel it."
            ),
            options=Defect.DEFECT_OPTIONS,
        )
