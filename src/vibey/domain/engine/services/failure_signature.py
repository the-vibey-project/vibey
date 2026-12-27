# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.failure_signature_interface import (
    FailureSignatureInterface,
)


@dataclass(frozen=True, slots=True)
class FailureSignature(FailureSignatureInterface):
    """One failure, reduced to what would be the same the next time the same fault hit."""

    failure_class: str
    digest: str
    """The hash of the class and the whole normalized detail; the identity compared."""
    excerpt: str
    """The normalized detail's head, for a person. Never compared."""

    def payload(self) -> dict[str, object]:
        return {
            "failure_class": self.failure_class,
            "signature": self.digest,
            "excerpt": self.excerpt,
        }

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> "FailureSignature | None":
        """The signature a `JobFailed` event recorded, or None for a payload no vibey wrote
        as one: such a record is skipped, never guessed at."""
        failure_class = payload.get("failure_class")
        digest = payload.get("signature")
        excerpt = payload.get("excerpt", "")
        if not (
            isinstance(failure_class, str) and isinstance(digest, str) and isinstance(excerpt, str)
        ):
            return None
        return cls(failure_class=failure_class, digest=digest, excerpt=excerpt)
