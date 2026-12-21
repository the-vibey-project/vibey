# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AuditChain` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.chained_audit_record import ChainedAuditRecord


@runtime_checkable
class AuditChainInterface(Protocol):
    def append_chained(
        self, event_type: str, actor: str, resource: str, detail: dict[str, Any] | None = ...
    ) -> ChainedAuditRecord:
        """Create and store a new :class:`ChainedAuditRecord`."""
        ...

    def verify_chain(self, records: list[ChainedAuditRecord]) -> bool:
        """Verify a sequence of :class:`ChainedAuditRecord` objects is untampered."""
        ...
