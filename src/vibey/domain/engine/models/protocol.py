# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Protocol:
    """ACP v1 vocabulary: method names, the enums the wire carries, and the error codes.

    Every spelling here is held against the official `agent-client-protocol` SDK's schema by
    `tests/domain/acp/test_protocol.py`, so a drift on either side fails a test instead of an
    editor. Value types and constants only (ADR-0016 exempts them from the interface rule).
    """

    PROTOCOL_VERSION: Final = 1

    """The one ACP major version vibey speaks, sent as `protocolVersion`."""

    INITIALIZE: Final = "initialize"

    AUTHENTICATE: Final = "authenticate"

    SESSION_NEW: Final = "session/new"

    SESSION_LOAD: Final = "session/load"

    SESSION_RESUME: Final = "session/resume"

    SESSION_LIST: Final = "session/list"

    SESSION_CLOSE: Final = "session/close"

    SESSION_PROMPT: Final = "session/prompt"

    SESSION_CANCEL: Final = "session/cancel"

    SESSION_SET_MODE: Final = "session/set_mode"

    SESSION_UPDATE: Final = "session/update"

    REQUEST_PERMISSION: Final = "session/request_permission"

    RESOURCE_NOT_FOUND: Final = -32002

    """A session, or another resource the request named, does not exist."""

    AUTH_REQUIRED: Final = -32000

    """The agent needs the client to authenticate first."""

    REQUEST_CANCELLED: Final = -32800

    """The request was cancelled before it completed."""
