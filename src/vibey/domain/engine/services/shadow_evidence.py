# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Evidence a shadow-mode reader records, which no model's prompt may be built from."""

from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.interfaces.shadow_evidence_interface import (
    ShadowEvidenceInterface,
)


class ShadowEvidence(ShadowEvidenceInterface):
    """Declared by `ShadowEvidenceInterface`."""

    CORPUS_PACKET: Final = "vibey_corpus_context_packet"

    def is_shadow(self, kind: object, payload: Mapping[str, object]) -> bool:
        return (
            kind is EventKind.ARTIFACT_PRODUCED
            and payload.get("artifact_type") == self.CORPUS_PACKET
        )
