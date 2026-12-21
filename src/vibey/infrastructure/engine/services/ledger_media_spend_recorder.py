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

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.services.interfaces.ledger_media_spend_recorder_interface import (
    LedgerMediaSpendRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.media_spend_ledger_interface import (
    MediaSpendLedgerInterface,
)


class LedgerMediaSpendRecorder(LedgerMediaSpendRecorderInterface):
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
                correlation_id=Correlation.delivery_correlation().for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
