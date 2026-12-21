# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import logging

from vibey.infrastructure.bootstrap.services.interfaces.services_extra_fields_formatter_interface import (
    ServicesExtraFieldsFormatterInterface,
)


class ServicesExtraFieldsFormatter(logging.Formatter, ServicesExtraFieldsFormatterInterface):
    """
    Custom formatter that appends extra fields from log records to the message.

    This ensures that any extra={...} dict passed to logger calls is included
    in the output, making structured logging data visible in console output.
    """

    # The attributes every LogRecord carries; anything else came from `extra={...}`. Held here,
    # not on BootstrapLogging: that module configures logging while it is being imported (inside
    # an Azure Functions worker) and its first record is formatted by this class.
    _STANDARD_LOG_RECORD_ATTRS = {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }

    def format(self, record: logging.LogRecord) -> str:
        # Get the base formatted message
        base_message = super().format(record)

        # Extract extra fields (attributes not in standard LogRecord)
        extra_fields = {
            key: value
            for key, value in record.__dict__.items()
            if key not in self._STANDARD_LOG_RECORD_ATTRS
        }

        # Append extra fields if present
        if extra_fields:
            try:
                extra_str = json.dumps(extra_fields, default=str)
                return f"{base_message} | {extra_str}"
            except (TypeError, ValueError):
                # Fallback for non-serializable objects
                return f"{base_message} | {extra_fields}"

        return base_message
