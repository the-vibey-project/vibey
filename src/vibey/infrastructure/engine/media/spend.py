# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Counting a media reservation against the cycle's cap, once.

A ``BudgetSpent`` with explicit ``dollars`` is the vendor-neutral spend shape the runaway
brake already sums (``application/budget_source.py``), so media spend needs no new event
kind and no new counting rule: it is simply in the same total the BUILD brake reads. The
``media_key`` in the payload makes the append idempotent under replay -- the key is the
provider-side idempotency key, so the same reservation is never counted twice.
"""

from datetime import UTC, datetime
from uuid import UUID

from vibey.domain.engine.correlation import DELIVERY_CORRELATION
from vibey.domain.engine.ledger import EventKind, Provenance, digest_event
from vibey.domain.engine.phase import Phase
from vibey.infrastructure.engine.engines.tailer import LedgerEventDraft
from vibey.infrastructure.engine.media.interfaces.media_interfaces import MediaSpendLedgerInterface


class LedgerMediaSpendRecorder:
    """Declared by ``application/interfaces/media.py::MediaSpendRecorder``."""

    def __init__(self, ledger: MediaSpendLedgerInterface) -> None:
        self._ledger = ledger

    async def record(
        self,
        project_id: UUID,
        cycle: int,
        *,
        key: str,
        dollars: float,
        asset_id: str,
        provider_id: str,
    ) -> None:
        for event in await self._ledger.all_for_project(project_id):
            if event.kind is EventKind.BUDGET_SPENT and event.payload.get("media_key") == key:
                return
        payload: dict[str, object] = {
            "turns": 0,
            "dollars": dollars,
            "media_key": key,
            "media_asset": asset_id,
            "media_provider": provider_id,
        }
        await self._ledger.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=EventKind.BUDGET_SPENT,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=DELIVERY_CORRELATION.for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=digest_event(payload),
            )
        )
