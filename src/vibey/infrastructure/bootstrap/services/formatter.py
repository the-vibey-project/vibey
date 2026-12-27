# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os

from vibey.infrastructure.bootstrap.services.interfaces.formatter_interface import (
    FormatterInterface,
)


class Formatter(FormatterInterface):
    """v2 log formatter: appends extra={} fields as `key=repr(value)` pairs.

    Distinct from the v1 ``ExtraFieldsFormatter`` at
    ``vibey.infrastructure.bootstrap.services.bootstrap_logging``, which uses a JSON-with-pipe
    layout for backwards compatibility.  ``configure_logging()`` installs the v2
    formatter; the v1 import path is preserved unchanged.
    """

    _STDLIB_LOG_RECORD_KEYS: frozenset[str] = frozenset(
        {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "lineno",
            "funcName",
            "created",
            "msecs",
            "relativeCreated",
            "thread",
            "threadName",
            "processName",
            "process",
            "message",
            "asctime",
            "taskName",
        }
    )

    @staticmethod
    def _debug_strict_check_enabled() -> bool:
        raw = os.environ.get("DEBUG_LOGGING_ENABLED", "")
        return raw.strip().lower() in {"1", "true", "yes", "on"}
