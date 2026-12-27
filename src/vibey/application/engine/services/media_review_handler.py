# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The jobs around media generation (plan sections 14.3 and 14.4): ``visual.media.prompt``,
``visual.media.preview``, ``visual.media.review`` and ``visual.media.regenerate``.

    plan -> prompt -> generate -> poll -> preview -> review --accept/waive--> (guard)
                ^                                      |
                +------- regenerate (new revision) <---+--reject direction--> DESIGN

None of them blocks a worker. A review is a parked job plus a ``human_gate`` row; the
answer decides each asset of the gallery, and a decision is an immutable record beside the
revision it is about. A regeneration is a new revision, never an overwrite, and each
revision's generation passes the same spend gate and cap as the first.

The review job is pinned to the revisions that existed when it was queued (its payload), so
re-delivering it after a regeneration has started answers about the same revisions rather
than the new ones.
"""

from __future__ import annotations

from collections.abc import Mapping

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.routed_back import RoutedBack
from vibey.application.engine.models.success import Success
from vibey.application.engine.services._enqueuer import _Enqueuer
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.design_ledger_interface import (
    DesignLedgerInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.media_review_handler_interface import (
    MediaReviewHandlerInterface,
)
from vibey.application.engine.services.interfaces.media_review_store_interface import (
    MediaReviewStoreInterface,
)
from vibey.application.engine.services.interfaces.visual_inventory_repository_interface import (
    VisualInventoryRepositoryInterface,
)
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_documents import MediaReviewDocuments
from vibey.application.engine.services.media_review_state import MediaReviewState
from vibey.application.engine.services.visual_route_back import VisualRouteBack
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.review_answer import ReviewAnswer
from vibey.domain.engine.models.review_answer_error import ReviewAnswerError
from vibey.domain.engine.models.visual_config import VisualConfig
from vibey.domain.engine.services.asset_status import AssetStatus
from vibey.domain.engine.services.visual_review import VisualReview


class MediaReviewHandler(MediaReviewHandlerInterface):
    """`visual.media.review`: park on one gate showing the gallery and read the answer.

    The answer is ``{"assets": {"<asset-id>": {"decision": "accept" | "waive" |
    "regenerate", "feedback": "..."}}}``, ``{"accept_all": true}``, or ``{"direction":
    "reject", "feedback": "..."}`` to send the stage back to DESIGN. An asset the answer
    leaves out is asked about again, on a new gate that lists only what is left."""

    REVIEW_GATE_KIND = "visual_asset_review"

    GALLERY = "gallery"

    @staticmethod
    def _asset_payload(job: JobRecord) -> tuple[str, int] | None:
        asset_id = job.payload.get("asset_id")
        revision = job.payload.get("revision", 1)
        if not isinstance(asset_id, str) or type(revision) is not int or revision < 1:
            return None
        return asset_id, revision

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepositoryInterface,
        reviews: MediaReviewStoreInterface,
        state: MediaReviewState,
        gates: HumanGateRepositoryInterface,
        jobs: JobRepositoryInterface,
        route_back: VisualRouteBack,
        ledger: DesignLedgerInterface,
        clock: ClockInterface,
    ) -> None:
        self._settings = settings
        self._inventories = inventories
        self._reviews = reviews
        self._state = state
        self._gates = gates
        self._queue = _Enqueuer(jobs)
        self._route_back = route_back
        self._ledger = ledger
        self._clock = clock
        self._docs = MediaReviewDocuments()

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != MediaHandler.REVIEW_KIND:
            return Failure(FailureClass.VIBEY, f"expected {MediaHandler.REVIEW_KIND} job")
        revisions = MediaReviewHandler._pinned_revisions(job)
        if revisions is None:
            return Failure(FailureClass.VIBEY, "review job payload needs a revisions map")
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        media, visual = configs
        if not media.generate:
            return Success({"skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        manifest = {} if inventory is None else MediaHandler.media_manifest(inventory)
        statuses = await self._state.pinned(job.project_id, job.cycle, revisions)
        if not all(status.settled for status in statuses):
            return Failure(FailureClass.WORK, "an asset of this review is not settled")

        problem = ""
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None and gate.answer is not None:
            parsed = VisualReview.parse_review_answer(
                gate.answer, tuple(revisions), max_feedback_chars=visual.max_feedback_chars
            )
            if isinstance(parsed, ReviewAnswerError):
                problem = parsed.detail
            else:
                applied = await self._apply(job, parsed, statuses, visual)
                if isinstance(applied, str):
                    problem = applied
                elif applied is not None:
                    return applied
                statuses = await self._state.pinned(job.project_id, job.cycle, revisions)

        waiting = [status for status in statuses if status.decision is None]
        if not waiting:
            await self._reviews.write_review(
                job.project_id, job.cycle, self._docs.decisions(statuses)
            )
            return Success({"decided": len(statuses)})
        return Park(self._gate_request(waiting, manifest, visual, problem))

    async def _apply(
        self,
        job: JobRecord,
        answer: ReviewAnswer,
        statuses: tuple[AssetStatus, ...],
        visual: VisualConfig,
    ) -> Queue.Outcome | str | None:
        """`None`: applied, go on. A string: why it could not be, to ask again. An outcome:
        the review is finished here (the direction was rejected)."""
        if answer.reject_direction:
            routed = await self._route_back.route(job, feedback=answer.direction_feedback)
            if not isinstance(routed, RoutedBack):
                return routed
            return Success({"routed_to": Phase.DESIGN.value, "cycle": routed.cycle})
        by_asset = {status.asset_id: status for status in statuses}
        for asset_id, intent in answer.intents.items():
            status = by_asset[asset_id]
            if (
                intent.decision is AssetDecision.REGENERATE
                and status.revision > visual.max_regenerations
            ):
                return (
                    f"{asset_id}: it has been regenerated {status.revision - 1} time(s), "
                    f"the limit is {visual.max_regenerations}; accept or waive it"
                )
            decision = MediaDecisionRecord(
                asset_id, status.revision, intent.decision, intent.feedback
            )
            try:
                written = await self._reviews.save_decision(job.project_id, job.cycle, decision)
            except ValueError as error:
                return f"{asset_id}: {error}"
            if written:
                await self._ledger.append(
                    job.project_id, job.cycle, job.id, None, self._decided(decision)
                )
            if intent.decision is AssetDecision.REGENERATE:
                await self._queue.enqueue(
                    job, MediaHandler.REGENERATE_KIND, revision=status.revision, asset_id=asset_id
                )
        return None

    def _decided(self, decision: MediaDecisionRecord) -> DesignEvent:
        return DesignEvent(
            kind=EventKind.VISUAL_ASSET_DECIDED,
            provenance=Provenance.TRUSTED,
            produced_at=self._clock.now(),
            payload=decision.to_data(),
        )

    @staticmethod
    def _gate_request(
        waiting: list[AssetStatus],
        manifest: Mapping[str, MediaManifestEntry],
        visual: VisualConfig,
        problem: str,
    ) -> HumanGateRequest:
        lines = []
        for status in waiting:
            kind = manifest[status.asset_id].modality.value
            lines.append(
                f"  - {status.asset_id} ({kind}, revision {status.revision}): {status.location}"
            )
        regeneration = (
            f"regenerate (needs feedback; at most {visual.max_regenerations} per asset)"
            if visual.max_regenerations
            else "regeneration is off"
        )
        prefix = f"Your last answer was not applied - {problem}\n\n" if problem else ""
        return HumanGateRequest(
            kind=MediaReviewHandler.REVIEW_GATE_KIND,
            prompt=(
                f"{prefix}Review the generated assets (gallery: "
                ".vibey/context/visual/previews/index.md):\n" + "\n".join(lines) + "\n\n"
                'Answer --raw \'{"assets": {"<asset-id>": {"decision": "accept"}}}\' with accept, '
                f"waive or {regeneration}, '{{\"accept_all\": true}}' to accept every one "
                'listed, or \'{"direction": "reject", "feedback": "..."}\' to send the '
                "visual stage back to DESIGN."
            ),
        )

    @staticmethod
    def _pinned_revisions(job: JobRecord) -> dict[str, int] | None:
        raw = job.payload.get("revisions")
        if not isinstance(raw, Mapping) or not raw:
            return None
        pinned: dict[str, int] = {}
        for asset_id, revision in raw.items():
            if not isinstance(asset_id, str) or type(revision) is not int or revision < 1:
                return None
            pinned[asset_id] = revision
        return pinned
