# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from vibey.infrastructure.bootstrap.models.chained_audit_record import ChainedAuditRecord
from vibey.infrastructure.bootstrap.services.audit import Audit
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.audit_chain_interface import (
    AuditChainInterface,
)


class AuditChain(AuditChainInterface):
    """Thread-safe, append-only sequence of :class:`ChainedAuditRecord` objects.

    Each new record's ``prev_hash`` is set to the ``record_hash`` of the most
    recently appended record (or ``None`` for the very first record), forming a
    cryptographic chain of custody.

    Parameters
    ----------
    storage_fn:
        Callable invoked with each new :class:`ChainedAuditRecord` immediately
        after it is appended.  Suitable for writing to a database, blob store,
        audit queue, or any other durable sink.  The callable is invoked while
        the internal lock is *not* held, so it may perform I/O without blocking
        concurrent appends.
    """

    def __init__(self, storage_fn: Callable[[ChainedAuditRecord], None]) -> None:
        self._storage_fn = storage_fn
        self._lock = threading.Lock()
        self._head_hash: str | None = None

    def append_chained(
        self,
        event_type: str,
        actor: str,
        resource: str,
        detail: dict[str, Any] | None = None,
    ) -> ChainedAuditRecord:
        """Create and store a new :class:`ChainedAuditRecord`.

        Parameters
        ----------
        event_type:
            Short label identifying the kind of action (e.g. ``"LOGIN"``).
        actor:
            Identity performing the action.
        resource:
            The object or endpoint being acted upon.
        detail:
            Optional mapping of additional metadata.  Defaults to ``{}``.

        Returns
        -------
        ChainedAuditRecord
            The newly created record, already passed to ``storage_fn``.
        """
        if detail is None:
            detail = {}

        with self._lock:
            prev_hash = self._head_hash
            record = ChainedAuditRecord(
                id=str(uuid.uuid4()),
                ts=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                event_type=event_type,
                actor=actor,
                resource=resource,
                detail=detail,
                prev_hash=prev_hash,
            )
            self._head_hash = record.record_hash

        Counters.bump_counter("audit.chain.append")
        self._storage_fn(record)
        return record

    def verify_chain(self, records: list[ChainedAuditRecord]) -> bool:
        """Verify a sequence of :class:`ChainedAuditRecord` objects is untampered.

        Delegates to the module-level :func:`verify_chain` function.
        """
        return Audit.verify_chain(records)
