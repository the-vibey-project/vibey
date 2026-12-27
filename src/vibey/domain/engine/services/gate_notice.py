# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Gate notices: whether a person was told a gate is waiting, as evidence.

A gate parks a job until a person answers it (ADR-0009), which only works if a person
knows. Every notice about a gate -- notice 0 when it is raised, reminder 1, 2, ... while
it waits -- ends in exactly one ledger record: `GateNotified` when at least one channel
took it, `GateNoticeUndeliverable` with the reason when none could. Nothing is assumed
delivered, and a gate nobody could be told about is said once, loudly, not never.

Pure: which notice is due, why none can be sent, and whether a channel's result was a
delivery. Sending and recording are the application's.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.notice_reason import NoticeReason
from vibey.domain.engine.services.interfaces.gate_notice_interface import GateNoticeInterface
from vibey.domain.engine.services.notice_channels import NoticeChannels


@dataclass(frozen=True, slots=True)
class GateNotice(GateNoticeInterface):
    """One notice about one gate, and what became of it."""

    RAISED_NOTICE: ClassVar = 0

    """The notice sent when a gate is raised. Reminders count up from 1."""

    DEFAULT_REMIND_AFTER_SECONDS: ClassVar = 86_400

    """A day: how long a gate waits before its first reminder, unless configured."""

    DEFAULT_REMIND_EVERY_SECONDS: ClassVar = 86_400

    """A day between reminders, unless configured."""

    DEFAULT_MAX_REMINDERS: ClassVar = 7

    """A week of daily reminders at the defaults; then the gate is left to `vibey gates`."""

    DEFAULT_SWEEP_INTERVAL_SECONDS: ClassVar = 300

    """How often an idle worker looks for due reminders: well inside any sensible cadence."""

    SILENT_REASONS: ClassVar = frozenset(
        {
            NoticeReason.DISABLED,
            NoticeReason.NO_CHANNEL,
            NoticeReason.CONFIG_INVALID,
            NoticeReason.UNWIRED,
        }
    )

    """Reasons no notice about the project's gates can reach anyone until something changes.
Said once per gate, at its raise notice; its reminders are then not attempted."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    job_id: UUID | None
    notice: int
    """0 for the raise, 1.. for each reminder: with `gate_id`, the notice's identity."""
    reason: NoticeReason | None = None
    """None when delivered; else why it reached nobody."""
    detail: str | None = None
    channels: Mapping[str, object] = field(default_factory=dict)
    """What each channel reported, as the sink returned it."""

    @property
    def delivered(self) -> bool:
        return self.reason is None

    @property
    def event_kind(self) -> EventKind:
        return EventKind.GATE_NOTIFIED if self.delivered else EventKind.GATE_NOTICE_UNDELIVERABLE

    def payload(self) -> dict[str, object]:
        body: dict[str, object] = {
            "gate_id": str(self.gate_id),
            "gate_kind": self.gate_kind,
            "job_id": str(self.job_id) if self.job_id is not None else None,
            "notice": self.notice,
        }
        if self.delivered:
            body["channels"] = dict(self.channels)
        else:
            body["reason"] = str(self.reason)
            body["detail"] = self.detail
        return body

    @classmethod
    @functools.cache
    def notice_channels(cls) -> NoticeChannels:
        return NoticeChannels()
