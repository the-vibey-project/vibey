# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.intake_source_kind import IntakeSourceKind


@dataclass(frozen=True, slots=True)
class IntakeSource:
    """Where a project's work was found. An offer is recorded verbatim and never parsed
    as a payment (10.b); every field describes an outside source and is data (SD-01 §4)."""

    MAX_URL: ClassVar[int] = 2048
    MAX_OFFER: ClassVar[int] = 500

    url: str
    kind: IntakeSourceKind = IntakeSourceKind.OTHER
    offer: str = ""

    def __post_init__(self) -> None:
        if not self.url.startswith(("https://", "http://")) or any(map(str.isspace, self.url)):
            raise ValueError(f"source url must be an http(s) URL: {self.url!r}")
        if len(self.url) > self.MAX_URL:
            raise ValueError(f"source url is longer than {self.MAX_URL} characters")
        if len(self.offer) > self.MAX_OFFER:
            raise ValueError(f"offer is longer than {self.MAX_OFFER} characters")

    def to_payload(self) -> dict[str, str]:
        return {"source_url": self.url, "source_kind": self.kind.value, "offer": self.offer}
