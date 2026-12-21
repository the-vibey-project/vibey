# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib

from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.domain.engine.services.interfaces.failure_normalizer_interface import (
    FailureNormalizerInterface,
)


class FailureNormalizer(FailureNormalizerInterface):
    """Reduces a failure to its signature. Stateless."""

    def normalize(self, detail: str) -> str:
        from vibey.domain.engine.services.defect import Defect

        text = detail
        for pattern, replacement in Defect._RULES:
            text = pattern.sub(replacement, text)
        return text.strip()

    def signature(self, failure_class: str, detail: str) -> FailureSignature:
        from vibey.domain.engine.services.defect import Defect

        normalized = self.normalize(detail)
        digest = hashlib.sha256(f"{failure_class}\x1f{normalized}".encode()).hexdigest()[:16]
        return FailureSignature(
            failure_class=failure_class,
            digest=digest,
            excerpt=normalized[: Defect.EXCERPT_LENGTH],
        )
