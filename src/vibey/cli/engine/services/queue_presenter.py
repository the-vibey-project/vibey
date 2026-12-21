# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Sequence
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.application.engine.services.queue_reap_report import QueueReapReport
from vibey.cli.engine.services.interfaces.queue_presenter_interface import QueuePresenterInterface
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import (
    PriorityChange,
)
from vibey.domain.engine.services.reap_verdict import ReapVerdict


class QueuePresenter(QueuePresenterInterface):
    """Renders the queue and changes to it as lines for a person, or as JSON."""

    def entries(self, entries: Sequence[QueueEntry]) -> list[str]:
        if not entries:
            return ["the queue is empty: nothing is running or waiting"]
        lines: list[str] = []
        position = 0
        for entry in entries:
            job = entry.job
            held = self._unclaimable(job)
            if held:
                place = "-"
            elif job.state is JobState.LEASED:
                place = "running"
            else:
                position += 1
                place = str(position)
            mark = f"bumped #{job.bump_seq}" if job.bump_seq is not None else ""
            item = f" {job.work_item_id}" if job.work_item_id is not None else ""
            pulled = ""
            if job.bump_seq is not None and not job.bump_named:
                pulled = "  (pulled in as a bumped job's dependency)"
            waits = ""
            if entry.waiting_on:
                count = len(entry.waiting_on)
                waits = f"  (waits on {count} job{'' if count == 1 else 's'})"
            lines.append(
                f"{place:>7}  {mark:<12} {job.state.value:<17} {job.kind} "
                f"[{job.phase.value}] {job.id}{item}{pulled}{waits}{held}"
            )
        bumped = sum(1 for entry in entries if entry.job.bump_seq is not None)
        lines.append(
            f"{len(entries)} unfinished job{'' if len(entries) == 1 else 's'}, "
            f"{bumped} bumped; the claim takes waiting work top to bottom"
        )
        return lines

    def entries_json(self, project_id: UUID, entries: Sequence[QueueEntry]) -> str:
        position = 0
        jobs: list[dict[str, object]] = []
        for entry in entries:
            job = entry.job
            place: int | None = None
            claimable = not self._unclaimable(job)
            if claimable and job.state is not JobState.LEASED:
                position += 1
                place = position
            jobs.append(
                {
                    "position": place,
                    "job_id": str(job.id),
                    "state": job.state.value,
                    "kind": job.kind,
                    "phase": job.phase.value,
                    "work_item_id": job.work_item_id,
                    "bump_seq": job.bump_seq,
                    "bump_named": job.bump_named,
                    "priority": job.priority,
                    "run_after": job.run_after.isoformat(),
                    "waiting_on": [str(dep) for dep in entry.waiting_on],
                    "claimable_here": claimable,
                }
            )
        return json.dumps({"project_id": str(project_id), "jobs": jobs}, indent=2)

    @staticmethod
    def _unclaimable(job: JobRecord) -> str:
        """Why no worker of this release will ever claim `job` -- a phase or a state a
        newer vibey wrote (vibey#287) -- or "" when one can. Such a row is shown, never
        given a place in a line it will not be taken from."""
        if not isinstance(job.phase, Phase):
            return f"  (not claimable by this vibey: phase {job.phase.value!r} is unknown)"
        if not isinstance(job.state, JobState):
            return f"  (not claimable by this vibey: state {job.state.value!r} is unknown)"
        return ""

    def change(self, change: PriorityChange) -> list[str]:
        if not change.changed:
            return [
                f"job {change.target}: {change.note} (recorded; by {change.requested_by})",
                *self._aftermath(change),
            ]
        verb = "un-bumped" if change.action is PriorityAction.UNBUMP else "bumped"
        lines = [f"{verb} job {change.target} (by {change.requested_by})"]
        if change.named:
            lines.append(
                "  it was already bumped for another job; it keeps its place and is now "
                "bumped by name"
            )
        for moved in change.moved:
            place = f"#{moved.bump_seq}" if moved.bump_seq is not None else f"was #{moved.previous}"
            lines.append(f"  moved    {place:<9} {moved.job_id}")
        for kept in change.kept:
            lines.append(f"  ahead    {'':<9} {kept}  (already bumped; keeps its place)")
        return [*lines, *self._aftermath(change)]

    @staticmethod
    def _aftermath(change: PriorityChange) -> list[str]:
        """What the request also cleared, and what it could not."""
        lines = [
            f"  swept    was #{m.previous:<5} {m.job_id}  (no longer needed by any named job)"
            for m in change.swept
        ]
        lines += [
            f"  left     {'':<9} {job_id}  (this vibey cannot write it, or one it cannot "
            "write needs it; not written)"
            for job_id in change.skipped
        ]
        return lines

    def change_json(self, change: PriorityChange) -> str:
        return json.dumps(
            {
                "action": change.action.value,
                "by": change.requested_by,
                "target": str(change.target),
                "changed": change.changed,
                "named": change.named,
                "note": change.note,
                "moved": [
                    {"job_id": str(m.job_id), "bump_seq": m.bump_seq, "previous": m.previous}
                    for m in change.moved
                ],
                "kept": [str(job_id) for job_id in change.kept],
                "swept": [
                    {"job_id": str(m.job_id), "bump_seq": m.bump_seq, "previous": m.previous}
                    for m in change.swept
                ],
                "skipped": [str(job_id) for job_id in change.skipped],
            },
            indent=2,
        )

    def reap(self, report: QueueReapReport) -> list[str]:
        """What the pass did, what is stuck, and what it could not read -- in that order,
        so the last lines are the ones that need a person."""
        verb = "would" if report.dry_run else "did"
        lines = [
            f"queue reap for project {report.project_id}"
            + (" (dry run: nothing was changed)" if report.dry_run else "")
        ]
        if report.acted:
            lines.append(f"reaped ({verb}):")
            lines.extend(f"  {self._verdict(v)}" for v in report.acted)
        else:
            lines.append("reaped: nothing")
        if report.surfaced:
            lines.append("stuck, surfaced, nothing moved:")
            lines.extend(f"  {self._verdict(v)}" for v in report.surfaced)
        if report.cleared:
            lines.append("no longer stuck, closed on the ledger:")
            lines.extend(f"  {self._verdict(v)}" for v in report.cleared)
        if report.policy is not None:
            mark = "verified" if report.policy.verified else "NOT VERIFIED"
            lines.append(f"broker policy {report.policy.policy!r}: {mark} ({report.policy.detail})")
        lines.extend(f"note: {note}" for note in report.notes)
        lines.extend(f"UNREAD: {source}" for source in report.unreadable)
        return lines

    def reap_json(self, report: QueueReapReport) -> str:
        return json.dumps(
            {
                "project_id": str(report.project_id),
                "dry_run": report.dry_run,
                "ok": report.ok,
                "acted": [v.payload() for v in report.acted],
                "surfaced": [v.payload() for v in report.surfaced],
                "cleared": [v.payload() for v in report.cleared],
                "policy": (
                    None
                    if report.policy is None
                    else {
                        "name": report.policy.policy,
                        "verified": report.policy.verified,
                        "detail": report.policy.detail,
                    }
                ),
                "notes": list(report.notes),
                "unreadable": list(report.unreadable),
            },
            indent=2,
        )

    @staticmethod
    def _verdict(verdict: ReapVerdict) -> str:
        return (
            f"{verdict.action.value:<11} {verdict.condition.value:<14} {verdict.subject} "
            f"on {verdict.queue}: {verdict.measured:g} {verdict.unit} "
            f"(threshold {verdict.threshold:g})"
        )
