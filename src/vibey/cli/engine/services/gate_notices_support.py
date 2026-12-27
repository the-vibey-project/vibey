# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.cli.engine.services.gate_readers_opener import GateReadersOpener
from vibey.cli.engine.services.gate_reminders_presenter import GateRemindersPresenter
from vibey.cli.engine.services.interfaces.gate_notices_support_interface import (
    GateNoticesSupportInterface,
)
from vibey.domain.engine.models.notice_reason import NoticeReason

if TYPE_CHECKING:
    from vibey.cli.engine.services.gate_notice_doctor import GateNoticeDoctor
    from vibey.cli.engine.services.gate_reminders_command import GateRemindersCommand


class GateNoticesSupport(GateNoticesSupportInterface):
    """Gate notices at the command line: `vibey gates --remind`, and `vibey doctor`'s line.

    `vibey gates --remind` runs one reminder sweep -- the one an idle worker runs every
    `[notifications] sweep_interval_seconds` -- so a supervisor can schedule it where no worker
    idles: every open gate with no raise notice on record gets one, and every gate its
    project's schedule says is due a reminder gets it. Each notice is recorded as delivered or
    undeliverable. `--dry-run` lists what is due and sends nothing. The human reading comes
    first; `--json` is the same report for a program (doctrine 7). Exits 1 when any project's
    notices could not be read: nothing was concluded, or sent, for it (10.g).

    `vibey doctor` reports how many open gates are in projects nobody will be told about --
    notifications off (the default), on with no channel, or a `[notifications]` table that does
    not parse -- as `WARN`, beside the gates that will be. A report, not a failure: the gates
    are still listed by `vibey gates`.
    """

    CHECK_NAME: Final = "gate-notices"

    REASON_WORDS: Final = {
        NoticeReason.DISABLED: "notifications disabled",
        NoticeReason.NO_CHANNEL: "notifications on, but no channel",
        NoticeReason.CONFIG_INVALID: "[notifications] does not parse",
    }

    @classmethod
    @functools.cache
    def gate_reminders_presenter(cls) -> GateRemindersPresenter:
        return GateRemindersPresenter()

    @classmethod
    @functools.cache
    def gate_reminders(cls) -> GateRemindersCommand:
        from vibey.cli.engine.services.gate_reminders_command import GateRemindersCommand

        return GateRemindersCommand()

    @classmethod
    @functools.cache
    def gate_readers(cls) -> GateReadersOpener:
        return GateReadersOpener()

    @classmethod
    @functools.cache
    def gate_notice_doctor(cls) -> GateNoticeDoctor:
        from vibey.cli.engine.services.gate_notice_doctor import GateNoticeDoctor

        return GateNoticeDoctor()
