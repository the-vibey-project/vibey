# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.models.notice_reason import NoticeReason


class GateNotices:
    """Telling a person a gate is waiting -- and recording whether anyone was told.

    A human gate parks a job until a person answers (ADR-0009). Before this, a gate's one
    notification went out when it was raised, only if the project had opted in, and a
    notification that could not go out -- the default, since `[notifications] enabled` is
    false -- left no trace at all: 39 gates sat open for up to five weeks with nothing to say
    that nobody had been told.

    `GateNoticeService` sends one notice and records what became of it, always: delivered on
    at least one channel (`GateNotified`), or undeliverable with the reason
    (`GateNoticeUndeliverable`) and a warning. `GateReminder` sweeps open gates on each
    project's declared schedule: a gate with no raise notice on record gets one, and a gate
    still open after `remind_after_seconds` is reminded every `remind_every_seconds`, at most
    `max_reminders` times. A project nobody can hear is said once per gate, at its raise
    notice, and not reminded about. The worker's idle loop runs the sweep; `vibey gates
    --remind` runs it on demand, so a supervisor can schedule it.

    Each notice is recorded at most once per gate and notice number, fleet-wide: the ledger,
    not the process, is the record, so a replayed sweep records nothing new. Delivery itself
    is at-least-once -- two sweeps racing on one gate may both send before either records --
    and the record is deduplicated by that identity (10.g).
    """

    BUDGET_GATE_KIND: Final = "budget_exhausted"

    """The one gate kind whose notice is worded as a budget decision."""

    SILENCE_DETAIL: Final[Mapping[NoticeReason, str]] = {
        NoticeReason.DISABLED: (
            "[notifications] enabled is false, so nobody will be told this gate is waiting; "
            "enable a channel, or watch `vibey gates`"
        ),
        NoticeReason.NO_CHANNEL: (
            "[notifications] is enabled with no webhook, messaging, email or SMS channel, so there is "
            "nowhere to send a notice"
        ),
        NoticeReason.UNWIRED: "this process was composed without a notification sink",
    }

    """What each silent reason means, in the words the warning and the ledger carry."""
