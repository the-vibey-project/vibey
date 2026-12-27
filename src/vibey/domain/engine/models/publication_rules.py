# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from types import MappingProxyType

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.invalid_publication_rules import InvalidPublicationRules
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy


@dataclass(frozen=True, slots=True)
class PublicationRules:
    """The data the policy applies, in one place (ADR-0018): widening what is
    published is a change to this value and nothing else."""

    allowed: Mapping[EventKind, frozenset[str]] = field(
        default_factory=lambda: PublicationPolicy.DEFAULT_ALLOWLIST
    )
    chatter: frozenset[EventKind] = PublicationPolicy.ENGINE_CHATTER
    withheld_provenance: frozenset[Provenance] = PublicationPolicy.DEFAULT_WITHHELD_PROVENANCE
    path_token: str = PublicationPolicy.DEFAULT_PATH_TOKEN
    email_token: str = PublicationPolicy.DEFAULT_EMAIL_TOKEN
    private_segment_token: str = PublicationPolicy.DEFAULT_PRIVATE_SEGMENT_TOKEN
    publish_redactions: bool = True
    scheme: str = PublicationPolicy.PUBLICATION_SCHEME

    def __post_init__(self) -> None:
        for kind, names in self.allowed.items():
            refused = names & PublicationPolicy.NEVER_PUBLISHED_FIELDS
            if refused:
                raise InvalidPublicationRules(
                    f"{kind.value} may not publish {', '.join(sorted(refused))}: "
                    "that field is never published"
                )
        # A copy the caller cannot mutate after the check.
        object.__setattr__(self, "allowed", MappingProxyType(dict(self.allowed)))

    @property
    def never_published(self) -> frozenset[str]:
        return PublicationPolicy.NEVER_PUBLISHED_FIELDS

    @property
    def fingerprint(self) -> str:
        return sha256(
            Ledger.canonical_bytes(
                {
                    "scheme": self.scheme,
                    "allowed": {kind.value: sorted(names) for kind, names in self.allowed.items()},
                    "chatter": sorted(kind.value for kind in self.chatter),
                    "withheld_provenance": sorted(p.value for p in self.withheld_provenance),
                    "never_published": sorted(PublicationPolicy.NEVER_PUBLISHED_FIELDS),
                    "path_token": self.path_token,
                    "email_token": self.email_token,
                    "private_segment_token": self.private_segment_token,
                    "publish_redactions": self.publish_redactions,
                }
            )
        ).hexdigest()
