# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redaction on write, ported in spirit from the *loop family: credentials and
people's private details must never reach the ledger column, because the ledger is replicated into every
receiving worktree's .vibey/handoff/ledger.jsonl and read by whichever
engine is rotated in next. Pure text transform -- no I/O, safe to unit test
without a database, and applied by the ledger repository immediately
before a payload is persisted."""

from __future__ import annotations

import functools
from collections.abc import Mapping

from vibey.infrastructure.engine.services.interfaces.credential_redactor_interface import (
    CredentialRedactorInterface,
)
from vibey.infrastructure.engine.services.payload_redactor import PayloadRedactor


class CredentialRedactor(CredentialRedactorInterface):
    """`redact_payload` as an object, for the publication policy's last pass.

    The seam is declared where it is consumed, as the domain's
    `CredentialRedactorInterface` (domain/publication_policy.py), so the policy
    stays pure and the redaction stays in one place (`PayloadRedactor`), which
    also redacts people's private details (7.c).
    """

    @staticmethod
    def redact_payload(payload: Mapping[str, object]) -> dict[str, object]:
        """Recursively redacts sensitive key names, vendor-shaped secret patterns and
        people's private details (7.c), inside nested mappings, lists and free text.

        Static because it is the stable call site of the ledger appender, the log
        processor, the wire logs and the in-memory ledger fake."""
        return PayloadRedactor.payload_redactor().redact(payload)

    @staticmethod
    def contains_secret(payload: Mapping[str, object]) -> bool:
        """True if the payload holds a credential or a private detail -- useful for a fast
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
