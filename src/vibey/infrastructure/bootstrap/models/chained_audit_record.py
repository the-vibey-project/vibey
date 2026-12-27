# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChainedAuditRecord:
    """An immutable audit event linked to its predecessor via ``prev_hash``.

    Fields
    ------
    id
        UUID4 string uniquely identifying this record.
    ts
        UTC ISO-8601 timestamp (``Z`` suffix) at creation time.
    event_type
        Caller-supplied label such as ``"LOGIN"``, ``"EXPORT"``, ``"DELETE"``.
    actor
        Identity performing the action (user, service principal, system).
    resource
        The object or endpoint being acted upon.
    detail
        Arbitrary key-value metadata; must be JSON-serialisable.
    prev_hash
        ``record_hash`` of the preceding record, or ``None`` for the chain head.
    record_hash
        SHA-256 hex digest of the canonical JSON of all other fields.
        Computed automatically by :meth:`__post_init__` when left as the
        empty-string sentinel ``""``.
    """

    id: str
    ts: str
    event_type: str
    actor: str
    resource: str
    detail: dict[str, Any]
    prev_hash: str | None
    record_hash: str = field(default="")

    def __post_init__(self) -> None:
        from vibey.infrastructure.bootstrap.services.audit import Audit

        if self.record_hash == "":
            self.record_hash = Audit._compute_record_hash(
                id=self.id,
                ts=self.ts,
                event_type=self.event_type,
                actor=self.actor,
                resource=self.resource,
                detail=self.detail,
                prev_hash=self.prev_hash,
            )
