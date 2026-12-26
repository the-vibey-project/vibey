# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping, Sequence
from dataclasses import fields
from datetime import UTC, datetime

from vibey.cli.engine.services.interfaces.surface_presenter_interface import (
    SurfacePresenterInterface,
)
from vibey.infrastructure.engine.models.surface_dead_letter_record import SurfaceDeadLetterRecord


class SurfacePresenter(SurfacePresenterInterface):
    """Renders the surface lanes' records for a person, or for a program."""

    def dead_letter_line(self, record: SurfaceDeadLetterRecord) -> str:
        line = (
            f"{record.id} {self._stamp(record.dead_lettered_at)} "
            f"{record.surface}.{record.operation} reason={record.reason} op={record.op_id} "
            f"attempts={record.attempts} retained={'yes' if record.retained else 'no'}"
        )
        if record.answered_at is not None:
            line += f" answered {self._stamp(record.answered_at)} by {record.answered_by}"
        return line

    def dead_letters_human(self, records: Sequence[SurfaceDeadLetterRecord]) -> list[str]:
        if not records:
            return ["no parked operations"]
        lines = [self.dead_letter_line(record) for record in records]
        lines.append(f"{len(records)} parked operation{'' if len(records) == 1 else 's'}")
        return lines

    def dead_letters_json(self, records: Sequence[SurfaceDeadLetterRecord]) -> str:
        document = {
            "dead_letters": [
                {field.name: getattr(record, field.name) for field in fields(record)}
                for record in records
            ]
        }
        return json.dumps(document, indent=2, default=self._plain)

    def ping_line(
        self, surface: str, answer: Mapping[str, object] | None, error: str | None
    ) -> str:
        if answer is None:
            return f"surface {surface}: unavailable ({' '.join(str(error).split())})"
        return (
            f"surface {surface}: ok instance={answer['instance']} "
            f"backend={answer['backend']} since={answer['started_at']}"
        )

    def ping_json(
        self, results: Sequence[tuple[str, Mapping[str, object] | None, str | None]]
    ) -> str:
        document = {
            surface: {"ok": False, "error": error} if answer is None else {"ok": True, **answer}
            for surface, answer, error in results
        }
        return json.dumps(document, indent=2, default=self._plain)

    @staticmethod
    def _stamp(moment: datetime) -> str:
        return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _plain(value: object) -> str:
        """What JSON has no type for: a time and an id."""
        return value.isoformat() if isinstance(value, datetime) else str(value)
