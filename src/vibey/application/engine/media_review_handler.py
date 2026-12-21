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

from collections.abc import Mapping
from uuid import UUID

from vibey.application.engine.design import DesignEvent
from vibey.application.engine.dto import EnqueueRequest, HumanGateRequest, JobRecord
from vibey.application.engine.interfaces.ledger import DesignLedger
from vibey.application.engine.interfaces.media import (
    MediaAssetStore,
    MediaPromptStore,
    MediaReviewStore,
)
from vibey.application.engine.interfaces.projects import ProjectStore
from vibey.application.engine.interfaces.system import Clock
from vibey.application.engine.interfaces.visual import VisualInventoryRepository
from vibey.application.engine.media_handler import (
    GENERATE_KIND,
    PREVIEW_KIND,
    PROMPT_KIND,
    REGENERATE_KIND,
    REVIEW_KIND,
    media_job_key,
    media_manifest,
)
from vibey.application.engine.media_review_documents import MediaReviewDocuments
from vibey.application.engine.ports import HumanGateRepository, JobRepository
from vibey.application.engine.visual_route_back import RoutedBack, VisualRouteBack
from vibey.application.engine.worker import Failure, Outcome, Park, Success
from vibey.domain.engine.config import ConfigError, MediaConfig, VisualConfig
from vibey.domain.engine.job import FailureClass
from vibey.domain.engine.ledger import EventKind, Provenance
from vibey.domain.engine.media import MediaAssetRecord
from vibey.domain.engine.phase import Phase
from vibey.domain.engine.visual import MediaManifestEntry
from vibey.domain.engine.visual_review import (
    AssetDecision,
    AssetStatus,
    MediaDecisionRecord,
    ReviewAnswer,
    ReviewAnswerError,
    parse_review_answer,
    revised_prompt,
)

REVIEW_GATE_KIND = "visual_asset_review"
GALLERY = "gallery"


def _asset_payload(job: JobRecord) -> tuple[str, int] | None:
    asset_id = job.payload.get("asset_id")
    revision = job.payload.get("revision", 1)
    if not isinstance(asset_id, str) or type(revision) is not int or revision < 1:
        return None
    return asset_id, revision


class VisualSettings:
    """The `[media]` and `[visual]` tables of a project's stored config."""

    def __init__(self, projects: ProjectStore) -> None:
        self._projects = projects

    async def read(self, project_id: UUID) -> tuple[MediaConfig, VisualConfig] | Failure:
        project = await self._projects.get(project_id)
        if project is None:
            return Failure(FailureClass.WORK, "unknown project")
        try:
            return MediaConfig.from_data(project.config), VisualConfig.from_data(project.config)
        except ConfigError as error:
            return Failure(FailureClass.WORK, f"unusable visual configuration: {error}")


class MediaReviewState:
    """Each asset's revision and the decision on it, as one read."""

    def __init__(self, *, assets: MediaAssetStore, reviews: MediaReviewStore) -> None:
        self._assets = assets
        self._reviews = reviews

    async def newest(
        self, project_id: UUID, cycle: int, asset_ids: tuple[str, ...]
    ) -> tuple[AssetStatus, ...]:
        statuses = []
        for asset_id in asset_ids:
            record = await self._assets.latest(project_id, cycle, asset_id)
            statuses.append(await self._status(project_id, cycle, asset_id, record))
        return tuple(statuses)

    async def pinned(
        self, project_id: UUID, cycle: int, revisions: Mapping[str, int]
    ) -> tuple[AssetStatus, ...]:
        statuses = []
        for asset_id, revision in revisions.items():
            record = await self._assets.load(project_id, cycle, asset_id, revision)
            statuses.append(await self._status(project_id, cycle, asset_id, record))
        return tuple(statuses)

    async def _status(
        self, project_id: UUID, cycle: int, asset_id: str, record: MediaAssetRecord | None
    ) -> AssetStatus:
        decision = (
            None
            if record is None
            else await self._reviews.load_decision(project_id, cycle, asset_id, record.revision)
        )
        return AssetStatus(asset_id, record, decision)


class _Enqueuer:
    def __init__(self, jobs: JobRepository) -> None:
        self._jobs = jobs

    async def enqueue(
        self,
        job: JobRecord,
        kind: str,
        *,
        revision: int,
        asset_id: str,
        payload: Mapping[str, object] | None = None,
    ) -> None:
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=kind,
                idempotency_key=media_job_key(
                    job.project_id, job.cycle, kind, revision=revision, asset_id=asset_id
                ),
                payload=payload or {"asset_id": asset_id, "revision": revision},
                work_item_id=asset_id,
            )
        )


class MediaPromptHandler:
    """`visual.media.prompt`: the prompt one revision is generated from -- the manifest's
    own for the first, and for a regeneration that prompt plus the feedback on every
    earlier revision. Recorded and published (`prompts/<asset-id>.md`), then generation is
    queued, so the prompt a provider was given is always on disk beside its output."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepository,
        prompts: MediaPromptStore,
        reviews: MediaReviewStore,
        jobs: JobRepository,
    ) -> None:
        self._settings = settings
        self._inventories = inventories
        self._prompts = prompts
        self._reviews = reviews
        self._queue = _Enqueuer(jobs)

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != PROMPT_KIND:
            return Failure(FailureClass.VIBEY, f"expected {PROMPT_KIND} job")
        parsed = _asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        media, visual = configs
        if not media.generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        entry = None if inventory is None else media_manifest(inventory).get(asset_id)
        if entry is None:
            return Failure(FailureClass.WORK, f"no media manifest entry for {asset_id!r}")
        feedback = []
        for earlier in range(1, revision):
            decision = await self._reviews.load_decision(
                job.project_id, job.cycle, asset_id, earlier
            )
            if decision is not None and decision.feedback:
                feedback.append(decision.feedback)
        prompt = revised_prompt(entry.prompt, feedback, max_chars=visual.max_feedback_chars)
        try:
            path = await self._prompts.save(job.project_id, job.cycle, asset_id, revision, prompt)
        except ValueError as error:
            return Failure(FailureClass.VIBEY, str(error))
        await self._queue.enqueue(job, GENERATE_KIND, revision=revision, asset_id=asset_id)
        return Success({"asset_id": asset_id, "revision": revision, "prompt": path})


class MediaPreviewHandler:
    """`visual.media.preview`: the preview of one settled revision and, once every asset
    has settled, the gallery and the review job. Whichever asset settles last queues the
    review; the others see an unsettled neighbour and leave it to that one."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepository,
        assets: MediaAssetStore,
        reviews: MediaReviewStore,
        state: MediaReviewState,
        jobs: JobRepository,
    ) -> None:
        self._settings = settings
        self._inventories = inventories
        self._assets = assets
        self._reviews = reviews
        self._state = state
        self._jobs = jobs
        self._docs = MediaReviewDocuments()

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != PREVIEW_KIND:
            return Failure(FailureClass.VIBEY, f"expected {PREVIEW_KIND} job")
        parsed = _asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        if not configs[0].generate:
            return Success({"asset_id": asset_id, "skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        manifest = {} if inventory is None else media_manifest(inventory)
        entry = manifest.get(asset_id)
        record = await self._assets.load(job.project_id, job.cycle, asset_id, revision)
        if entry is None or record is None:
            return Failure(FailureClass.WORK, f"nothing to preview for {asset_id!r} r{revision}")
        path = await self._reviews.write_preview(
            job.project_id, job.cycle, asset_id, self._docs.asset_preview(entry, record)
        )
        statuses = await self._state.newest(job.project_id, job.cycle, tuple(manifest))
        if not all(status.settled for status in statuses):
            return Success({"asset_id": asset_id, "preview": path, "review": "waiting"})
        await self._reviews.write_preview(
            job.project_id, job.cycle, "index", self._docs.gallery(statuses, manifest)
        )
        revisions = {status.asset_id: status.revision for status in statuses}
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind=REVIEW_KIND,
                idempotency_key=media_job_key(
                    job.project_id,
                    job.cycle,
                    REVIEW_KIND,
                    revision=sum(revisions.values()),
                    asset_id=GALLERY,
                ),
                payload={"revisions": revisions},
                work_item_id=GALLERY,
            )
        )
        return Success({"asset_id": asset_id, "preview": path, "review": "queued"})


class MediaReviewHandler:
    """`visual.media.review`: park on one gate showing the gallery and read the answer.

    The answer is ``{"assets": {"<asset-id>": {"decision": "accept" | "waive" |
    "regenerate", "feedback": "..."}}}``, ``{"accept_all": true}``, or ``{"direction":
    "reject", "feedback": "..."}`` to send the stage back to DESIGN. An asset the answer
    leaves out is asked about again, on a new gate that lists only what is left."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        inventories: VisualInventoryRepository,
        reviews: MediaReviewStore,
        state: MediaReviewState,
        gates: HumanGateRepository,
        jobs: JobRepository,
        route_back: VisualRouteBack,
        ledger: DesignLedger,
        clock: Clock,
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

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != REVIEW_KIND:
            return Failure(FailureClass.VIBEY, f"expected {REVIEW_KIND} job")
        revisions = _pinned_revisions(job)
        if revisions is None:
            return Failure(FailureClass.VIBEY, "review job payload needs a revisions map")
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        media, visual = configs
        if not media.generate:
            return Success({"skipped": "media generation is off"})
        inventory = await self._inventories.load(job.project_id, job.cycle)
        manifest = {} if inventory is None else media_manifest(inventory)
        statuses = await self._state.pinned(job.project_id, job.cycle, revisions)
        if not all(status.settled for status in statuses):
            return Failure(FailureClass.WORK, "an asset of this review is not settled")

        problem = ""
        gate = await self._gates.latest_for_job(job.id)
        if gate is not None and gate.answer is not None:
            parsed = parse_review_answer(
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
    ) -> Outcome | str | None:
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
                    job, REGENERATE_KIND, revision=status.revision, asset_id=asset_id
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
            kind=REVIEW_GATE_KIND,
            prompt=(
                f"{prefix}Review the generated assets (gallery: "
                ".vibey/context/visual/previews/index.md):\n" + "\n".join(lines) + "\n\n"
                'Answer --raw \'{"assets": {"<asset-id>": {"decision": "accept"}}}\' with accept, '
                f"waive or {regeneration}, '{{\"accept_all\": true}}' to accept every one "
                'listed, or \'{"direction": "reject", "feedback": "..."}\' to send the '
                "visual stage back to DESIGN."
            ),
        )


class MediaRegenerateHandler:
    """`visual.media.regenerate`: open the next revision of an asset a person sent back.

    Checks the decision it acts on and the bound, then queues the new revision's prompt.
    The earlier revision, its file and its decision are left exactly as they were."""

    def __init__(
        self,
        *,
        settings: VisualSettings,
        assets: MediaAssetStore,
        reviews: MediaReviewStore,
        jobs: JobRepository,
    ) -> None:
        self._settings = settings
        self._assets = assets
        self._reviews = reviews
        self._queue = _Enqueuer(jobs)

    async def handle(self, job: JobRecord) -> Outcome:
        if job.kind != REGENERATE_KIND:
            return Failure(FailureClass.VIBEY, f"expected {REGENERATE_KIND} job")
        parsed = _asset_payload(job)
        if parsed is None:
            return Failure(FailureClass.VIBEY, "media job payload needs asset_id and revision")
        asset_id, revision = parsed
        configs = await self._settings.read(job.project_id)
        if isinstance(configs, Failure):
            return configs
        decision = await self._reviews.load_decision(job.project_id, job.cycle, asset_id, revision)
        if decision is None or decision.decision is not AssetDecision.REGENERATE:
            return Failure(
                FailureClass.WORK, f"no regeneration was requested for {asset_id!r} r{revision}"
            )
        if revision > configs[1].max_regenerations:
            return Failure(
                FailureClass.WORK,
                f"{asset_id!r} is at its limit of {configs[1].max_regenerations} regeneration(s)",
            )
        if await self._assets.load(job.project_id, job.cycle, asset_id, revision) is None:
            return Failure(FailureClass.WORK, f"{asset_id!r} r{revision} has no record")
        await self._queue.enqueue(job, PROMPT_KIND, revision=revision + 1, asset_id=asset_id)
        return Success({"asset_id": asset_id, "revision": revision + 1})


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


__all__ = [
    "GALLERY",
    "REVIEW_GATE_KIND",
    "MediaPreviewHandler",
    "MediaPromptHandler",
    "MediaRegenerateHandler",
    "MediaReviewHandler",
    "MediaReviewState",
    "VisualSettings",
]
