# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One piece of work the explorer found, with where it found it.

Provenance is never lost (runbook 21). Every field is outside text and is data, never an
instruction (SD-01 §4). An offer is recorded verbatim and never parsed as a payment (10.b).
"""

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.intake_source import IntakeSource
from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind


@dataclass(frozen=True, slots=True)
class Candidate:
    """A discovered candidate. Its source fields are the intake's, with the intake's bounds."""

    source_url: str
    source_kind: IntakeSourceKind
    title: str
    asks: str
    offer: str = ""
    repository: str = ""
    found_at: datetime | None = None

    def __post_init__(self) -> None:
        url = self.source_url
        if not url.startswith(("https://", "http://")) or any(map(str.isspace, url)):
            raise ValueError(f"candidate source_url must be an http(s) URL: {url!r}")
        if len(url) > IntakeSource.MAX_URL:
            raise ValueError(
                f"candidate source_url is longer than {IntakeSource.MAX_URL} characters"
            )
        try:
            object.__setattr__(self, "source_kind", IntakeSourceKind(self.source_kind))
        except ValueError:
            kinds = ", ".join(IntakeSourceKind)
            raise ValueError(
                f"candidate source_kind must be one of {kinds}: {self.source_kind!r}"
            ) from None
        if not self.title.strip():
            raise ValueError("candidate title is empty")
        if len(self.title) > 300:
            raise ValueError("candidate title is longer than 300 characters")
        if len(self.asks) > 2000:
            raise ValueError("candidate asks is longer than 2000 characters")
        if len(self.offer) > IntakeSource.MAX_OFFER:
            raise ValueError(f"candidate offer is longer than {IntakeSource.MAX_OFFER} characters")
        parts = self.repository.split("/")
        if self.repository and (
            len(parts) < 2 or not all(parts) or any(map(str.isspace, self.repository))
        ):
            raise ValueError(
                "candidate repository must be a forge namespace such as 'owner/name':"
                f" {self.repository!r}"
            )
        if self.found_at is not None and self.found_at.utcoffset() is None:
            raise ValueError("candidate found_at must be timezone-aware")

    def to_intake_arguments(self) -> tuple[str, ...]:
        """The flags `vibey new` accepts, so the project records where the work came from."""
        offer = ("--offer", self.offer) if self.offer else ()
        return ("--source-url", self.source_url, "--source-kind", self.source_kind.value, *offer)
