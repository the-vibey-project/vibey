# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign default media provider: always on, free, local, no model, no network.

It draws a labelled, deterministic SVG placeholder for an image asset -- real enough to
lay a screen out around and to carry the asset through generation, moderation and
storage, and honest about being a placeholder rather than generated art. A self-hosted
model server is declared under ``[media.providers]``; this one needs no declaration and is
never turned off (sub-doctrine 8.b).
"""

from __future__ import annotations

import hashlib
from html import escape

from vibey.domain.engine.models.cost_estimate import CostEstimate
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest
from vibey.infrastructure.engine.services.artifact_inspector import ArtifactInspector
from vibey.infrastructure.engine.services.interfaces.placeholder_media_provider_interface import (
    PlaceholderMediaProviderInterface,
)


class PlaceholderMediaProvider(PlaceholderMediaProviderInterface):
    """Declared by ``application/interfaces/media.py::MediaProvider``."""

    PLACEHOLDER_ID = "placeholder"

    descriptor = MediaProviderDescriptor(
        provider_id=PLACEHOLDER_ID,
        modalities=frozenset({MediaModality.IMAGE}),
        reference_input_limit=0,
        output_formats=frozenset({"svg"}),
        region="local",
        retention_policy="none: nothing leaves this process",
        safety_policy="deterministic, no model",
        cost_per_unit=0.0,
        long_running=False,
        external=False,
    )

    def __init__(self, *, inspector: ArtifactInspector | None = None) -> None:
        self._inspector = inspector or ArtifactInspector()

    async def is_available(self) -> bool:
        return True

    async def estimate_cost(self, request: MediaGenerationRequest) -> CostEstimate:
        return CostEstimate(0.0)

    async def generate(self, request: MediaGenerationRequest, *, idempotency_key: str) -> MediaJob:
        return MediaJob(
            PlaceholderMediaProvider.PLACEHOLDER_ID,
            idempotency_key[:32],
            MediaJobState.SUCCEEDED,
            detail="drawn locally",
            asset_id=request.asset_id,
            output_format="svg",
        )

    async def poll_or_resume(self, job: MediaJob) -> MediaJob:
        return MediaJob(
            job.provider_id,
            job.operation_id,
            MediaJobState.SUCCEEDED,
            detail=job.detail,
            asset_id=job.asset_id,
            output_format="svg",
        )

    async def download(self, job: MediaJob) -> MediaArtifact:
        shade = hashlib.sha256(job.asset_id.encode()).hexdigest()
        fill = f"#{shade[:6]}"
        label = escape(job.asset_id, quote=True)
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" '
            'viewBox="0 0 640 360" role="img" aria-label="placeholder image">'
            f'<rect width="640" height="360" fill="{fill}" fill-opacity="0.35"/>'
            '<rect x="8" y="8" width="624" height="344" fill="none" stroke="#444" '
            'stroke-dasharray="8 6"/>'
            '<text x="320" y="170" text-anchor="middle" font-family="sans-serif" '
            'font-size="22" fill="#222">placeholder</text>'
            '<text x="320" y="204" text-anchor="middle" font-family="monospace" '
            f'font-size="16" fill="#222">{label}</text></svg>\n'
        )
        return MediaArtifact(job.asset_id, job.provider_id, "svg", svg.encode())

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult:
        return self._inspector.inspect(artifact)
