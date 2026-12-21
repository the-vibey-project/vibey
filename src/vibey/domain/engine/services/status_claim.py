# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The evidence-bounded status vocabulary (ADR-0040, sub-doctrine 10.f).

A claim about implementation, completion, failure or live operation is tied to the object
it is about, the evidence it rests on, and the scope and cutoff of that evidence. Where
evidence is missing, stale or contradictory, the state is `unknown`, not whatever it last was.

Pure: no I/O, no clock. `datetime` is used for arithmetic and comparison only; the caller
supplies `now`.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from vibey.domain.engine.models.evidence_source import EvidenceSource
from vibey.domain.engine.models.evidence_status import EvidenceStatus
from vibey.domain.engine.services.interfaces.status_claim_interface import StatusClaimInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.status_policy import StatusPolicy


@dataclass(frozen=True, slots=True)
class StatusClaim(StatusClaimInterface):
    """One status, with the object, source, scope and cutoff that bound it."""

    subject: str
    status: EvidenceStatus
    source: EvidenceSource
    locator: str
    scope: str
    cutoff: datetime
    detail: str = ""

    def __post_init__(self) -> None:
        for name, value in (
            ("subject", self.subject),
            ("locator", self.locator),
            ("scope", self.scope),
        ):
            if not value.strip():
                raise ValueError(f"{name} must not be empty")
        if self.cutoff.utcoffset() is None:
            raise ValueError("cutoff must be timezone-aware")

    def render(self) -> str:
        d = f" ({self.detail})" if self.detail else ""
        return (
            f"{self.subject}: {self.status.value}{d} — scope: {self.scope}; "  # noqa: RUF001
            f"source: {self.source.value} ({self.locator}); cutoff: {self.cutoff.isoformat()}"
        )

    def to_payload(self) -> dict[str, str]:
        return {
            "subject": self.subject,
            "status": self.status.value,
            "detail": self.detail,
            "source": self.source.value,
            "locator": self.locator,
            "scope": self.scope,
            "cutoff": self.cutoff.isoformat(),
        }

    @classmethod
    @functools.cache
    def status_policy(cls) -> StatusPolicy:
        from vibey.domain.engine.services.status_policy import StatusPolicy

        return StatusPolicy()
