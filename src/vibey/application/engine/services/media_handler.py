# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.media_handler_interface import (
    MediaHandlerInterface,
)
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.media import Media
from vibey.domain.engine.services.visual_inventory import VisualInventory


class MediaHandler(MediaHandlerInterface):
    """Durable ``visual.media.generate`` / ``visual.media.poll`` handlers (plan 14.2, 14.3); the
    prompt, preview, review and regenerate jobs around them are in ``media_review_handler``.

    ``generate`` picks a provider for one asset, pins the choice in the asset record, passes
    the spend gate, reserves the estimated cost against the cycle's cap and submits;
    ``poll`` resumes the provider's operation, downloads, moderates and stores the result.
    Neither blocks a worker: waiting is a ``Defer`` that releases the lease, and a person is
    a parked gate.

    Replay safety is the asset record's state machine -- ``SELECTED`` (provider pinned, so a
    replay never rotates again), ``SUBMITTING`` (the provider may already hold the request,
    so the same provider-side idempotency key is sent again), ``RUNNING`` (an operation id
    exists), then ``READY``/``BLOCKED``. Spend is reserved *before* submission, once per
    key, so a crash can only over-count, never let a paid call run uncounted.
    """

    PROMPT_KIND = "visual.media.prompt"

    GENERATE_KIND = "visual.media.generate"

    POLL_KIND = "visual.media.poll"

    PREVIEW_KIND = "visual.media.preview"

    REVIEW_KIND = "visual.media.review"

    REGENERATE_KIND = "visual.media.regenerate"

    NO_PROVIDER_GATE_KIND = "media_provider_needed"

    SPEND_GATE_KIND = "budget_exhausted"

    """Spend parks on the one gate kind every cap already uses, so `vibey gates answer` with
a `max_dollars` grant works for media exactly as it does for a BUILD session."""

    @staticmethod
    def media_job_key(
        project_id: UUID, cycle: int, kind: str, *, revision: int, asset_id: str
    ) -> str:
        """The queue's identity for one asset revision's job. The provider is chosen inside the
        job and pinned in the asset record, so the provider-scoped part of section 14.3's
        identity lives there (`MediaGenerationRequest.provider_key`)."""
        return Job.idempotency_key(project_id, cycle, kind, f"{revision}:{asset_id}")

    @staticmethod
    def media_manifest(inventory: VisualInventory) -> dict[str, MediaManifestEntry]:
        return {
            Media.media_asset_id(surface.screen_id, entry.asset_key): entry
            for surface in inventory.surfaces
            for entry in surface.media_manifest
        }

    @staticmethod
    def _settled(asset_id: str, record: MediaAssetRecord) -> Success:
        """The result of an asset that is already READY or BLOCKED: the same one the delivery
        that settled it returned, so a redelivery is indistinguishable from the first."""
        if record.state is MediaAssetState.READY:
            return Success({"asset_id": asset_id, "state": "ready", "path": record.artifact_path})
        reason = record.moderation.reason if record.moderation is not None else record.detail
        return Success({"asset_id": asset_id, "state": "blocked", "reason": reason})

    @staticmethod
    def _payload(job: JobRecord) -> tuple[str, int] | None:
        asset_id = job.payload.get("asset_id")
        revision = job.payload.get("revision", 1)
        if not isinstance(asset_id, str) or type(revision) is not int:
            return None
        return asset_id, revision
