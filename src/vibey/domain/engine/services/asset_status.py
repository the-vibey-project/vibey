# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.domain.engine.services.interfaces.asset_status_interface import AssetStatusInterface


@dataclass(frozen=True, slots=True)
class AssetStatus(AssetStatusInterface):
    """An asset as the review sees it: its newest revision and the decision on that revision."""

    asset_id: str
    record: MediaAssetRecord | None
    decision: MediaDecisionRecord | None

    @property
    def revision(self) -> int:
        """The revision this status is about; `0` before any exists."""
        return 0 if self.record is None else self.record.revision

    @property
    def location(self) -> str:
        """Where a reviewer finds it: its file, or why there is none."""
        if self.record is None:
            return "not generated"
        return (
            self.record.artifact_path
            or f"{self.record.state.value}: {self.record.detail or 'no file'}"
        )

    @property
    def settled(self) -> bool:
        from vibey.domain.engine.services.visual_review import VisualReview

        return self.record is not None and self.record.state in VisualReview.SETTLED_STATES

    @property
    def resolved(self) -> bool:
        """Accepted or waived *at the newest revision*: an accepted revision 1 does not
        cover a revision 2 that exists because someone asked for another."""
        return self.decision is not None and self.decision.decision is not AssetDecision.REGENERATE

    @property
    def undecided(self) -> bool:
        return self.settled and self.decision is None

    def reason(self) -> str:
        from vibey.domain.engine.services.visual_review import VisualReview

        if self.record is None:
            return f"{self.asset_id}: not generated"
        if self.record.state not in VisualReview.SETTLED_STATES:
            return f"{self.asset_id}: still being generated ({self.record.state.value})"
        if self.decision is None:
            return f"{self.asset_id}: revision {self.record.revision} awaits a decision"
        return f"{self.asset_id}: revision {self.record.revision} was sent for regeneration"
