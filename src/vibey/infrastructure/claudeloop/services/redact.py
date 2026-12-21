# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final

from vibey.infrastructure.claudeloop.services.interfaces.redact_interface import RedactInterface
from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor
from vibey.infrastructure.runners.services.structured_redactor import StructuredRedactor


class Redact(RedactInterface):
    """Recursive redaction of secret-shaped keys and credential-looking strings.

    Used by structlog, the JSONL audit log, and the per-run events.jsonl sink so
    PII/credential masking is consistent everywhere (see SECURITY.md).

    A thin adapter over the family's one redactor in vibey-runners-common (sub-doctrine 10.e): the
    credential shapes and the key list are shared, this module only picks the marker and the
    shape set a runner's logs want. The two functions stay at module level, as a method of last
    resort, because every audit, event and logging call site imports them by name."""

    REDACTED_VALUE = "***REDACTED***"

    _REDACTOR: Final = StructuredRedactor(
        SecretTextRedactor(SecretTextRedactor.ALL_SHAPES, marker=REDACTED_VALUE), REDACTED_VALUE
    )

    @staticmethod
    def redact_string(value: str) -> str:
        return Redact._REDACTOR.redact_string(value)

    @staticmethod
    def redact[T](value: T) -> T:
        """Recursively redact secret keys and credential-shaped substrings."""
        return Redact._REDACTOR.redact(value)
