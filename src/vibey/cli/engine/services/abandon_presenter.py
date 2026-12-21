# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.application.engine.contracts.abandonment_report import AbandonmentReport
from vibey.cli.engine.services.interfaces.abandon_presenter_interface import (
    AbandonPresenterInterface,
)
from vibey.domain.engine.models.phase import Phase


class AbandonPresenter(AbandonPresenterInterface):
    """Renders an abandonment as a short plain block, or as the JSON contract."""

    def report(self, report: AbandonmentReport, *, dry_run: bool) -> list[str]:
        project = report.project
        named = f"{project.name} ({project.project_id})"
        if report.already_abandoned:
            change = "nothing would change" if dry_run else "nothing was changed"
            return [f"{named} is already abandoned; {change}."]
        lines = ["Dry run: nothing was written."] if dry_run else []
        verb = "Would abandon" if dry_run else "Abandoned"
        lines.append(
            f"{verb} {named}: {report.left.value} -> {Phase.ABANDONED.value}, "
            f"cycle {project.cycle}."
        )
        lines.append(f"  by {report.by} (account {report.account})")
        lines.append(f"  reason: {report.reason}")
        cancel = "would cancel" if dry_run else "cancelled"
        lines.append(f"  {cancel} {self._count(len(report.jobs), 'job')}")
        lines.extend(f"    {job.id} {job.kind} (was {job.state.value})" for job in report.jobs)
        withdraw = "would withdraw" if dry_run else "withdrew"
        lines.append(f"  {withdraw} {self._count(len(report.gates), 'gate')}")
        lines.extend(f"    {gate.gate_id} {gate.kind}" for gate in report.gates)
        return lines

    def document(self, report: AbandonmentReport, *, dry_run: bool) -> dict[str, object]:
        project = report.project
        return {
            "project_id": str(project.project_id),
            "name": project.name,
            "from": report.left.value,
            "to": Phase.ABANDONED.value,
            "cycle": project.cycle,
            "dry_run": dry_run,
            "already_abandoned": report.already_abandoned,
            "written": report.written,
            "reason": report.reason,
            "by": report.by,
            "account": report.account,
            "cancelled_jobs": [
                {"job_id": str(job.id), "kind": job.kind, "state": job.state.value}
                for job in report.jobs
            ],
            "withdrawn_gates": [
                {
                    "gate_id": str(gate.gate_id),
                    "kind": gate.kind,
                    "job_id": str(gate.job_id) if gate.job_id is not None else None,
                }
                for gate in report.gates
            ],
        }

    def report_json(self, report: AbandonmentReport, *, dry_run: bool) -> str:
        return json.dumps(self.document(report, dry_run=dry_run), indent=2)

    @staticmethod
    def _count(count: int, noun: str) -> str:
        listed = ":" if count else ""
        return f"{count} {noun}{'' if count == 1 else 's'}{listed}"
