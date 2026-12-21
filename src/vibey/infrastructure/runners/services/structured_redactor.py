# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redaction of a nested value: secret-named keys, then credential-shaped text.

claudeloop's and codexloop's `redact` were two copies of this walk with two key lists; they
are now this one class, configured with the marker and the engine they want (12.c)."""

from __future__ import annotations

from typing import Any, Final

from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.interfaces.structured_redactor_interface import (
    StructuredRedactorInterface,
)


class StructuredRedactor(StructuredRedactorInterface):
    """Walks dicts, lists and tuples; a secret-named key loses its value, a string its secrets."""

    DEFAULT_SENSITIVE_KEYS: Final[frozenset[str]] = frozenset(
        {
            "api_key",
            "apikey",
            "authorization_token",
            "access_token",
            "refresh_token",
            "client_secret",
            "secret_value",
            "secret",
            "password",
            "authorization",
            "x_api_key",
            "anthropic_api_key",
            "openai_api_key",
            "codex_api_key",
            "bearer",
            "token",
        }
    )

    """The union of the key names claudeloop and codexloop each redacted, normalised: lower case
and `-` as `_`, so `X-Api-Key` and `x_api_key` are one name."""

    def __init__(
        self,
        text_redactor: SecretTextRedactorInterface,
        marker: str,
        sensitive_keys: frozenset[str] = DEFAULT_SENSITIVE_KEYS,
    ) -> None:
        self._text = text_redactor
        self._marker = marker
        self._keys = sensitive_keys

    def redact_string(self, value: str) -> str:
        return self._text.redact(value)

    def redact[T](self, value: T) -> T:
        walked: Any = value
        if isinstance(walked, dict):
            out: dict[Any, Any] = {}
            for key, item in walked.items():
                if str(key).lower().replace("-", "_") in self._keys:
                    out[key] = self._marker
                else:
                    out[key] = self.redact(item)
            return out  # type: ignore[return-value]
        if isinstance(walked, list):
            return [self.redact(item) for item in walked]  # type: ignore[return-value]
        if isinstance(walked, tuple):
            return tuple(self.redact(item) for item in walked)  # type: ignore[return-value]
        if isinstance(walked, str):
            return self._text.redact(walked)  # type: ignore[return-value]
        return value
