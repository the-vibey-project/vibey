# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Recursive redaction of secret-shaped keys and credential-looking strings.

Used by structlog, the JSONL audit log, and the per-run events.jsonl sink so
PII/credential masking is consistent everywhere (see SECURITY.md).

A thin adapter over the family's one redactor in vibey-runners-common (sub-doctrine 10.e): the
credential shapes and the key list are shared, this module only picks the marker and the
shape set a runner's logs want. The two functions stay at module level, as a method of last
resort, because every audit, event and logging call site imports them by name."""

from __future__ import annotations

from typing import Final

from vibey_runners.common.infrastructure.secret_text_redactor import SecretTextRedactor
from vibey_runners.common.infrastructure.structured_redactor import StructuredRedactor

REDACTED_VALUE = "***REDACTED***"

_REDACTOR: Final = StructuredRedactor(
    SecretTextRedactor(SecretTextRedactor.ALL_SHAPES, marker=REDACTED_VALUE), REDACTED_VALUE
)


def redact_string(value: str) -> str:
    return _REDACTOR.redact_string(value)


def redact[T](value: T) -> T:
    """Recursively redact secret keys and credential-shaped substrings."""
    return _REDACTOR.redact(value)
