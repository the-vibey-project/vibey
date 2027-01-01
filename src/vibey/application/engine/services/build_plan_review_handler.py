# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Holds BUILD until a person has seen what was planned (`[build] review_plan`).

Every implement job of the plan depends on this one, so nothing is paid for until the gate
is answered. The prompt is read from the queued jobs, so it shows any edit made since."""

from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.build_plan_review_handler_interface import (
    BuildPlanReviewHandlerInterface,
)
from vibey.application.engine.services.interfaces.build_replan_interface import (
    BuildReplanInterface,
)
from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.application.engine.services.interfaces.gate_preflight_interface import (
    GatePreflightInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.services.job import Job


class BuildPlanReviewHandler(BuildPlanReviewHandlerInterface):
    KIND = "build.plan_review"

    def __init__(
        self,
        *,
        jobs: JobRepositoryInterface,
        gates: HumanGateRepositoryInterface,
        preflight: GatePreflightInterface | None = None,
        checkout: CheckoutViewInterface | None = None,
        replanner: BuildReplanInterface | None = None,
    ) -> None:
        self._replanner = replanner
        self._checkout = checkout
        self._preflight = preflight
        self._jobs = jobs
        self._gates = gates

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        gate = await self._gates.latest_for_job(job.id)
        answer = gate.answer if gate is not None and gate.answer is not None else {}
        if answer.get("choice") == "build":
            return Success({"reviewed": True})
        refused = ""
        if answer.get("choice") == "replan" and gate is not None and self._replanner is not None:
            blockers = await self._replanner.replan(
                job,
                notes=str(answer.get("notes") or "").strip(),
                by=gate.answered_by or "unknown",
            )
            if not blockers:
                return Success({"replanned": True})
            refused = f"Cannot plan again: {'; '.join(blockers)}.\n\n"
        return Park(
            HumanGateRequest(
                kind=Job.PLAN_REVIEW_GATE_KIND,
                prompt=refused + await self._prompt(job),
                options=("build",) if self._replanner is None else ("build", "replan"),
            )
        )

    async def _prompt(self, job: JobRecord) -> str:
        lines = ["Nothing is built until you answer. The plan:", ""]
        items = await self._jobs.list_for_cycle(
            job.project_id, cycle=job.cycle, kind="build.implement"
        )
        count = f"{len(items)} item{'' if len(items) == 1 else 's'}"
        lines[-1:] = [f"{count}, longest chain {self._longest_chain(items)}.", ""]
        for item in items:
            lines.append(f"{item.work_item_id}: {item.payload.get('title', '')}")
            after = item.payload.get("depends_on_items")
            why = item.payload.get("depends_why")
            if isinstance(after, (list, tuple)) and after:
                known = why if isinstance(why, Mapping) else {}
                reasons = (f"{dep} ({known.get(dep, 'planned')})" for dep in after)
                lines.append(f"  after: {', '.join(reasons)}")
            verification = item.payload.get("verification")
            commands = verification.get("commands", ()) if isinstance(verification, Mapping) else ()
            if isinstance(commands, (list, tuple)):
                lines.extend(f"  [{n}] {command}" for n, command in enumerate(commands, 1))
        if invented := self._new_folders(items):
            lines += ["", "New folders this plan would create:"]
            lines.extend(f"  {folder}/ ({first})" for folder, first in invented.items())
        if self._preflight is not None:
            missing = await self._preflight.missing(job)
            if missing:
                lines += ["", "Cannot run as planned:"]
                lines.extend(
                    f"  {each.subject}: {each.command} ({each.program} {each.reason})"
                    for each in missing
                )
        lines.append("")
        lines.append(
            f"To change a command: vibey plan set-command {job.project_id} ITEM NUMBER 'COMMAND'"
        )
        lines.append(
            f"To stop an item waiting: vibey plan remove-dependency {job.project_id} ITEM DEP"
        )
        lines.append("To start building: vibey answer <this gate's id> --choice build")
        if self._replanner is not None:
            lines.append(
                "To plan again: vibey answer <this gate's id> --choice replan --notes 'what "
                "to change' (uses one cycle)"
            )
        return "\n".join(lines)

    def _longest_chain(self, items: Sequence[JobRecord]) -> int:
        """The most items that must run one after another: what bounds how far more
        workers can shorten the build."""
        needs: dict[str, tuple[str, ...]] = {}
        for item in items:
            after = item.payload.get("depends_on_items")
            needs[str(item.work_item_id)] = (
                tuple(map(str, after)) if isinstance(after, (list, tuple)) else ()
            )
        length: dict[str, int] = {}
        # Each pass settles at least one more link, whatever order the jobs came back in.
        for _ in needs:
            for item_id, after in needs.items():
                length[item_id] = 1 + max((length.get(dep, 0) for dep in after), default=0)
        return max(length.values(), default=0)

    def _new_folders(self, items: Sequence[JobRecord]) -> dict[str, str]:
        """The topmost folder each planned file would add to the checkout, with the first
        item that names it: a planner that guesses a layout shows up here."""
        found: dict[str, str] = {}
        if self._checkout is None:
            return found
        for item in items:
            hints = item.payload.get("files_touched_hint", ())
            if not isinstance(hints, (list, tuple)):
                continue
            for hint in hints:
                parts = PurePosixPath(str(hint)).parts[:-1]
                for depth in range(1, len(parts) + 1):
                    folder = "/".join(parts[:depth])
                    if not self._checkout.exists(folder):
                        found.setdefault(folder, str(item.work_item_id))
                        break
        return found
