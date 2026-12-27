# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The visual-ready guard's asset evidence (plan section 14.4): which generated assets are
not yet accepted or waived, read from the asset records and the decisions beside them."""

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.visual_asset_evidence_interface import (
    VisualAssetEvidenceInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_state import MediaReviewState
from vibey.domain.engine.models.visual_config import VisualConfig
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.domain.engine.services.visual_inventory import VisualInventory
from vibey.domain.engine.services.visual_review import VisualReview


class VisualAssetEvidence(VisualAssetEvidenceInterface):
    """Nothing blocks when no asset was generated (`[media] generate = false`: no evidence
    is expected) or when `[visual] require_assets_accepted = false`. A person can always
    waive the whole stage instead; the guard only asks accepted stages for their assets."""

    def __init__(self, *, state: MediaReviewState) -> None:
        self._state = state

    async def unresolved(
        self, project: ProjectRecord, inventory: VisualInventory
    ) -> tuple[str, ...]:
        media = MediaConfig.from_data(project.config)
        visual = VisualConfig.from_data(project.config)
        if not media.generate or not visual.require_assets_accepted:
            return ()
        statuses = await self._state.newest(
            project.project_id, project.cycle, tuple(MediaHandler.media_manifest(inventory))
        )
        return VisualReview.unresolved(statuses)
