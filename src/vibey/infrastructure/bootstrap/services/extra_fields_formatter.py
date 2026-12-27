# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging

from vibey.infrastructure.bootstrap.services.formatter import Formatter
from vibey.infrastructure.bootstrap.services.interfaces.extra_fields_formatter_interface import (
    ExtraFieldsFormatterInterface,
)


class ExtraFieldsFormatter(logging.Formatter, ExtraFieldsFormatterInterface):
    """Render structured extras after the base format string.

    Output: ``<base>  key1='value1' key2=42 key3=<MyObj>``.  Two-space gap is
    intentional so ``grep ' key='`` finds field hits without matching the
    message body.
    """

    def __init__(
        self,
        fmt: str | None = "%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt: str | None = None,
        style: str = "%",
        validate: bool = True,
    ) -> None:
        super().__init__(fmt=fmt, datefmt=datefmt, style=style, validate=validate)  # type: ignore[arg-type]

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        extras: list[str] = []
        for key, value in record.__dict__.items():
            if key in Formatter._STDLIB_LOG_RECORD_KEYS or key.startswith("_"):
                continue
            extras.append(f"{key}={value!r}")
        if not extras:
            return base
        return f"{base}  " + " ".join(extras)
