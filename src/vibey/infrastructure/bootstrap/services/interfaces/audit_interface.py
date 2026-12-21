# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Audit` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.chained_audit_record import ChainedAuditRecord


@runtime_checkable
class AuditInterface(Protocol):
    @staticmethod
    def mask_email_field(value: str | None) -> str:
        """Ergonomic alias of :func:`mask_email_address`."""
        ...

    @staticmethod
    def truncate_field(name: str, value: Any) -> Any:
        """Apply ``AUDIT_TRUNCATED_FIELDS`` truncation when applicable."""
        ...

    @staticmethod
    def build_audit_extra(operation: str, **fields: Any) -> dict[str, Any]:
        """Construct the ``extra={}`` dict for an audit log call."""
        ...

    @staticmethod
    def verify_chain(records: list[ChainedAuditRecord]) -> bool:
        """Verify the integrity of an ordered list of :class:`ChainedAuditRecord` objects."""
        ...
