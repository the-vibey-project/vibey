# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from typing import Final


class SessionLogSupport:
    """An ACP session's own log, as the hub keeps it (SP-ACP, migration 0023).

    A session's log is append-only, like the ledger: each event is one row named by the session and
    its `seq`, never changed or removed once written; a mode change, a project attach and a close are
    new rows. The log keeps what the editor showed of the session -- the operator's messages, vibey's
    replies, the tool calls -- so `session/load` can show it again. Live ledger summaries are not
    kept: they are re-readable from the ledger itself.

    Value types and constants only (ADR-0016 exempts them from the interface rule). Pure.
    """

    SESSION_ID_SHAPE: Final = re.compile(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    )

    """A session id as vibey mints one: a random UUID in its canonical lower-case form. A client
names a session to load, resume or close by it; anything else names no session of vibey's."""

    SESSION_PAGE: Final = 200

    """The most sessions, or events, the hub returns in one page; a reader asks again after the
last one it was given."""

    STORED_EVENT_BYTES: Final = 48 * 1024

    """The most one event's payload may take as JSON. Module-level because it is not an adopter's
choice: the hub reads no request body over 64 KiB (`infrastructure/hub/app.py::MAX_BODY_BYTES`,
the same for every hub), and an event is sent as one body with its `seq` and `kind` around it.
Text past this is cut, ending in "...", before the event is queued, so no event is ever one the
hub would refuse for its size. `tests/application/acp/test_acp_session_journal.py` holds the two
limits together."""

    MAX_CWD_CHARS: Final = 4096

    """The longest folder a session may be kept under: PATH_MAX on Linux and macOS."""
