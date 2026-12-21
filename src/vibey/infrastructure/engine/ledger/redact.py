# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redaction on write, ported in spirit from the *loop family: secrets must
never reach the ledger column, because the ledger is replicated into every
receiving worktree's .vibey/handoff/ledger.jsonl and read by whichever
engine is rotated in next. Pure text transform -- no I/O, safe to unit test
without a database, and applied by the ledger repository immediately
before a payload is persisted."""

import re
from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.interfaces.publication_policy_interface import CredentialRedactorInterface
from vibey.infrastructure.engine.ledger.interfaces.redact_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.credential_shapes import (
    REDACTED,
    CredentialShape,
    RunCursor,
)
from vibey.infrastructure.runners.secret_text_redactor import SecretTextRedactor

# The engine and the credential-shape catalogue live in vibey-runners-common now, where
# claudeloop, codexloop and the repository's secret scan read the same one (sub-doctrine
# 10.e). They are re-exported here because the ledger's callers and tests import them from
# this module.

_SENSITIVE_KEY_NAMES = re.compile(
    r"(api[_-]?key|secret|password|passwd|token|auth[_-]?header|private[_-]?key|access[_-]?key)",
    re.IGNORECASE,
)

_TEXT_REDACTOR: Final[SecretTextRedactorInterface] = SecretTextRedactor()


def _redact_value(key: str | None, value: object) -> object:
    if key is not None and _SENSITIVE_KEY_NAMES.search(key):
        return REDACTED
    if isinstance(value, str):
        return _TEXT_REDACTOR.redact(value)
    if isinstance(value, Mapping):
        return redact_payload(value)
    if isinstance(value, list | tuple):
        return [_redact_value(None, item) for item in value]
    return value


def redact_payload(payload: Mapping[str, object]) -> dict[str, object]:
    """Recursively redacts sensitive key names and vendor-shaped secret
    patterns found anywhere in the payload, including inside nested
    mappings, lists, and free text."""
    return {key: _redact_value(key, value) for key, value in payload.items()}


def contains_secret(payload: Mapping[str, object]) -> bool:
    """True if redact_payload would change anything -- useful for a fast
    assertion in tests without diffing the whole structure."""
    return redact_payload(payload) != dict(payload)


class CredentialRedactor:
    """`redact_payload` as an object, for the publication policy's last pass.

    The seam is declared where it is consumed, as the domain's
    `CredentialRedactorInterface` (domain/publication_policy.py), so the policy
    stays pure and the credential patterns stay here, in one place.
    """

    def redact(self, payload: Mapping[str, object]) -> Mapping[str, object]:
        return redact_payload(payload)


CREDENTIAL_REDACTOR: Final[CredentialRedactorInterface] = CredentialRedactor()
"""The redactor `vibey ledger export` gives the publication policy. Annotated with
the interface so `mypy --strict` checks the class against its declared seam."""


__all__ = [
    "CREDENTIAL_REDACTOR",
    "REDACTED",
    "RunCursor",
    "CredentialRedactor",
    "CredentialShape",
    "SecretTextRedactor",
    "contains_secret",
    "redact_payload",
]
