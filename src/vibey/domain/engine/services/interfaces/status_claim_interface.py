# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for evidence-bounded status claims (ADR-0040, sub-doctrine 10.f).

Mirrors `vibey/domain/status_claim.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under
TYPE_CHECKING only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.evidence_source import EvidenceSource
    from vibey.domain.engine.models.evidence_status import EvidenceStatus


@runtime_checkable
class StatusClaimInterface(Protocol):
    """A status that names its object, its evidence source, its scope and its cutoff."""

    subject: str

    status: EvidenceStatus

    source: EvidenceSource

    locator: str

    scope: str

    cutoff: datetime

    detail: str

    def render(self) -> str:
        """The claim as one line a person can read."""
        ...

    def to_payload(self) -> dict[str, str]:
        """The claim as text-only fields a surface can serialise."""
        ...
