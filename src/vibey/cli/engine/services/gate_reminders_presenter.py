# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.application.engine.contracts.gate_reminder_report import GateReminderReport
from vibey.cli.engine.services.interfaces.gate_reminders_presenter_interface import (
    GateRemindersPresenterInterface,
)


class GateRemindersPresenter(GateRemindersPresenterInterface):
    """Renders one reminder sweep for a person, or as JSON for a program."""

    def lines(self, report: GateReminderReport) -> list[str]:
        verb = "due" if report.dry_run else "sent"
        count = len(report.planned) if report.dry_run else len(report.sent)
        lines = [
            f"{report.waiting} open gate{'' if report.waiting == 1 else 's'}; "
            f"{count} notice{'' if count == 1 else 's'} {verb}"
        ]
        for planned in report.planned:
            lines.append(
                f"  due     {self._label(planned.notice)} gate {planned.gate_id} "
                f"({planned.gate_kind}), waiting {int(planned.waited_seconds // 3600)}h"
            )
        for notice in report.sent:
            outcome = "told" if notice.delivered else f"UNDELIVERABLE ({notice.reason})"
            lines.append(
                f"  {outcome:<7} {self._label(notice.notice)} gate {notice.gate_id} "
                f"({notice.gate_kind})"
            )
            if not notice.delivered and notice.detail:
                lines.append(f"          {notice.detail}")
        for source in report.unreadable:
            lines.append(f"  UNREADABLE {source}: nothing was sent for it")
        return lines

    def json(self, report: GateReminderReport) -> str:
        return json.dumps(
            {
                "project_id": str(report.project_id) if report.project_id is not None else None,
                "dry_run": report.dry_run,
                "waiting": report.waiting,
                "sent": [
                    {
                        **notice.payload(),
                        "project_id": str(notice.project_id),
                        "delivered": notice.delivered,
                    }
                    for notice in report.sent
                ],
                "planned": [
                    {
                        "project_id": str(planned.project_id),
                        "gate_id": str(planned.gate_id),
                        "gate_kind": planned.gate_kind,
                        "notice": planned.notice,
                        "waited_seconds": planned.waited_seconds,
                    }
                    for planned in report.planned
                ],
                "unreadable": list(report.unreadable),
                "ok": report.ok,
            },
            indent=2,
        )

    @staticmethod
    def _label(notice: int) -> str:
        return "raise notice" if notice == 0 else f"reminder {notice}"
