# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CredentialRedactor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class CredentialRedactorInterface(Protocol):
    @staticmethod
    def redact_payload(payload: Mapping[str, object]) -> dict[str, object]:
        """Recursively redacts sensitive key names and vendor-shaped secret patterns and private details found anywhere in the payload, including inside nested mappings, lists, and free text."""
        ...

    @staticmethod
    def contains_secret(payload: Mapping[str, object]) -> bool:
        """True if the payload holds a credential or a private detail -- useful for a fast assertion in tests without diffing the whole structure."""
        ...

    def redact(self, payload: Mapping[str, object]) -> Mapping[str, object]: ...

    @classmethod
    def credential_redactor(cls) -> CredentialRedactorInterface: ...
