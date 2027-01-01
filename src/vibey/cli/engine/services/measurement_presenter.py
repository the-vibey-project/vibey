# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey measure show`'s words: an evidence-bounded header (10.f), then one line each."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from vibey.cli.engine.services.interfaces.measurement_presenter_interface import (
    MeasurementPresenterInterface,
)
from vibey.domain.engine.models.evidence_status import EvidenceStatus
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.services.measurement_codec import MeasurementCodec


class MeasurementPresenter(MeasurementPresenterInterface):
    def header(
        self,
        *,
        kind: str | None,
        name: str | None,
        fleet: UUID,
        project: UUID | None,
        measurements: Sequence[Measurement],
        read_at: datetime,
        unreadable: int,
        partial: int,
        cut: bool,
        unread_beyond: int | None,
    ) -> list[str]:
        """Object, source, cutoff and state. `unread_beyond` is set when a filtered read
        stopped at that many records of a ledger, so what lies beyond them is unknown."""
        source = f"source: MeasurementRecorded events in the ledger of {fleet} (fleet)"
        if project is not None:
            source += f" and of {project}"
        newest = "none recorded"
        if measurements:
            latest = max(m.ended_at for m in measurements)
            newest = f"newest measurement ended {latest.isoformat()}"
        notes: list[str] = []
        if unreadable:
            notes.append(f"{unreadable} unreadable")
        if partial:
            notes.append(f"{partial} with unreadable readings")
        if cut:
            notes.append("older ones cut by --limit")
        beyond = "" if unread_beyond is None else f" in the newest {unread_beyond} records read"
        if measurements:
            if beyond:
                notes.append(f"older records beyond the newest {unread_beyond} not read")
            state = f"measured ({', '.join([f'{len(measurements)} shown', *notes])})"
        else:
            said = ", ".join([f"no measurement recorded{beyond}", *notes])
            state = f"{EvidenceStatus.UNKNOWN} ({said})"
        return [
            f"object: measurements (kind: {kind or 'any'}, name: {name or 'any'})",
            source,
            f"cutoff: {newest} ; read at {read_at.isoformat()}",
            f"state: {state}",
        ]

    def lines(self, measurements: Sequence[Measurement]) -> list[str]:
        return [self._line(m) for m in measurements]

    def document(self, header: Sequence[str], measurements: Sequence[Measurement]) -> str:
        body: dict[str, object] = {}
        for line in header:
            key, value = line.split(": ", 1)
            body[key] = value
        codec = MeasurementCodec()
        body["measurements"] = [codec.encode(m) for m in measurements]
        return json.dumps(body, sort_keys=True)

    @staticmethod
    def _line(measurement: Measurement) -> str:
        line = (
            f"{measurement.ended_at.isoformat()} {measurement.subject.kind} "
            f"{measurement.subject.name} {measurement.outcome}"
        )
        line += "".join(f" {r.metric}={r.value:g}" for r in measurement.readings)
        return f"{line} ({measurement.detail})" if measurement.detail else line
