# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

from vibey.domain.engine.models.event_kind import EventKind
from vibey.infrastructure.engine.repositories.gate_notice_draft_builder import (
    GateNoticeDraftBuilder,
)
from vibey.infrastructure.engine.repositories.interfaces.gate_notice_store_support_interface import (
    GateNoticeStoreSupportInterface,
)


class GateNoticeStoreSupport(GateNoticeStoreSupportInterface):
    """Gate notices on the ledger: `GateNotified` and `GateNoticeUndeliverable`.

    A notice is recorded once per gate and notice number, fleet-wide. In one transaction the
    store takes an advisory lock on that identity, reads whether either kind is on record for
    it -- whoever wrote it -- and appends only when neither is. Two sweeps racing on one gate
    decide one after the other, and the second writes nothing. The event is filed under the
    project's cycle and phase as they stand when it lands, with no engine and no job of its
    own -- the gate's job is in the payload, as `GateAnswered` files it -- and is `trusted`: vibey's own account of what it sent. The application role holds
    `SELECT` and `INSERT` on the ledger (`ledger_guard.APP_ROLE_GRANTS`): everything this needs.

    Declared by `interfaces/gate_notice_store_interface.py` (ADR-0016).
    """

    NOTICE_KINDS: Final = (EventKind.GATE_NOTIFIED.value, EventKind.GATE_NOTICE_UNDELIVERABLE.value)

    @classmethod
    @functools.cache
    def gate_notice_drafts(cls) -> GateNoticeDraftBuilder:
        return GateNoticeDraftBuilder()
