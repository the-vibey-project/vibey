# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from dataclasses import dataclass

from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.services.interfaces.media_generation_request_interface import (
    MediaGenerationRequestInterface,
)
from vibey.domain.engine.services.media import Media


@dataclass(frozen=True, slots=True)
class MediaGenerationRequest(MediaGenerationRequestInterface):
    asset_id: str
    modality: MediaModality
    prompt: str
    output_format: str | None = None
    reference_digests: tuple[str, ...] = ()

    @property
    def prompt_digest(self) -> str:
        return hashlib.sha256(self.prompt.encode()).hexdigest()

    def provider_key(self, *, revision: int, provider_id: str) -> str:
        """What a provider may de-duplicate a repeated submission on."""
        return Media.media_job_subject(
            visual_revision=revision,
            asset_id=self.asset_id,
            provider_id=provider_id,
            prompt_digest=self.prompt_digest,
        )
