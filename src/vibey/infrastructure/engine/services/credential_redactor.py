# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redaction on write, ported in spirit from the *loop family: secrets must
never reach the ledger column, because the ledger is replicated into every
receiving worktree's .vibey/handoff/ledger.jsonl and read by whichever
engine is rotated in next. Pure text transform -- no I/O, safe to unit test
without a database, and applied by the ledger repository immediately
before a payload is persisted."""

from __future__ import annotations

import functools
import re
from collections.abc import Mapping
from typing import Final

from vibey.infrastructure.engine.services.interfaces.credential_redactor_interface import (
    CredentialRedactorInterface,
)
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor


class CredentialRedactor(CredentialRedactorInterface):
    """`redact_payload` as an object, for the publication policy's last pass.

    The seam is declared where it is consumed, as the domain's
    `CredentialRedactorInterface` (domain/publication_policy.py), so the policy
    stays pure and the credential patterns stay here, in one place.
    """

    _SENSITIVE_KEY_NAMES = re.compile(
        r"(api[_-]?key|secret|password|passwd|token|auth[_-]?header|private[_-]?key|access[_-]?key)",
        re.IGNORECASE,
    )

    #: The two names a turn's token counts travel under (`TurnCompleted`). Each
    #: contains "token", and each is a count: a whole number under exactly one of
    #: these names is kept, anything else under them is redacted as before.
    _COUNT_KEY_NAMES: Final[frozenset[str]] = frozenset({"input_tokens", "output_tokens"})

    _TEXT_REDACTOR: Final[SecretTextRedactorInterface] = SecretTextRedactor()

    @staticmethod
    def _redact_value(key: str | None, value: object) -> object:
        if key in CredentialRedactor._COUNT_KEY_NAMES and type(value) is int:
            return value
        if key is not None and CredentialRedactor._SENSITIVE_KEY_NAMES.search(key):
            return CredentialShapes.REDACTED
        if isinstance(value, str):
            return CredentialRedactor._TEXT_REDACTOR.redact(value)
        if isinstance(value, Mapping):
            return CredentialRedactor.redact_payload(value)
        if isinstance(value, list | tuple):
            return [CredentialRedactor._redact_value(None, item) for item in value]
        return value

    @staticmethod
    def redact_payload(payload: Mapping[str, object]) -> dict[str, object]:
        """Recursively redacts sensitive key names and vendor-shaped secret
        patterns found anywhere in the payload, including inside nested
        mappings, lists, and free text."""
        return {key: CredentialRedactor._redact_value(key, value) for key, value in payload.items()}

    @staticmethod
    def contains_secret(payload: Mapping[str, object]) -> bool:
        """True if redact_payload would change anything -- useful for a fast
        assertion in tests without diffing the whole structure."""
        return CredentialRedactor.redact_payload(payload) != dict(payload)

    def redact(self, payload: Mapping[str, object]) -> Mapping[str, object]:
        return CredentialRedactor.redact_payload(payload)

    @classmethod
    @functools.cache
    def credential_redactor(cls) -> CredentialRedactor:
        return CredentialRedactor()

    """The redactor `vibey ledger export` gives the publication policy. Annotated with
the interface so `mypy --strict` checks the class against its declared seam."""
