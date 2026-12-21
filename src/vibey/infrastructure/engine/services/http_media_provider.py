# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Callable, Mapping
from typing import Any

from vibey.application.engine.models.media_provider_error import MediaProviderError
from vibey.application.engine.models.media_provider_unavailable import MediaProviderUnavailable
from vibey.domain.engine.models.cost_estimate import CostEstimate
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_job import MediaJob
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.media_provider_config import MediaProviderConfig
from vibey.domain.engine.models.media_provider_descriptor import MediaProviderDescriptor
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.services.media_generation_request import MediaGenerationRequest
from vibey.infrastructure.engine.contracts.transport_response import TransportResponse
from vibey.infrastructure.engine.models.http_provider import HttpProvider
from vibey.infrastructure.engine.models.media_transport_error import MediaTransportError
from vibey.infrastructure.engine.services.artifact_inspector import ArtifactInspector
from vibey.infrastructure.engine.services.interfaces.http_media_provider_interface import (
    HttpMediaProviderInterface,
)
from vibey.infrastructure.engine.services.interfaces.media_transport_interface import (
    MediaTransportInterface,
)


class HttpMediaProvider(HttpMediaProviderInterface):
    """Declared by ``application/interfaces/media.py::MediaProvider``."""

    def __init__(
        self,
        config: MediaProviderConfig,
        *,
        transport: MediaTransportInterface,
        environ: Callable[[str], str | None],
        inspector: ArtifactInspector | None = None,
        timeout: float = HttpProvider.DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._config = config
        self._transport = transport
        self._environ = environ
        self._inspector = inspector or ArtifactInspector()
        self._timeout = timeout
        self.descriptor = MediaProviderDescriptor(
            provider_id=config.provider_id,
            modalities=frozenset(MediaModality(m) for m in config.modalities),
            reference_input_limit=config.reference_input_limit,
            output_formats=frozenset(config.output_formats),
            region=config.region,
            retention_policy=config.retention_policy,
            safety_policy=config.safety_policy,
            cost_per_unit=config.cost_per_unit,
            long_running=config.long_running,
            external=config.external,
            declared_paid=config.declared_paid,
        )

    async def is_available(self) -> bool:
        try:
            response = await self._call("GET", "/v1/health", None, max_bytes=4096)
        except (MediaTransportError, MediaProviderError):
            return False
        return response.status == 200

    async def estimate_cost(self, request: MediaGenerationRequest) -> CostEstimate:
        """The declared figure, one asset being one unit: the human's declaration is what
        the spend gate bounds, so a server's own number cannot raise it."""
        return CostEstimate(self._config.cost_per_unit)

    async def generate(self, request: MediaGenerationRequest, *, idempotency_key: str) -> MediaJob:
        body = json.dumps(
            {
                "modality": request.modality.value,
                "prompt": request.prompt,
                "output_format": request.output_format,
                "reference_digests": list(request.reference_digests),
            }
        ).encode()
        data = self._json(
            await self._call(
                "POST", "/v1/generate", body, extra={"Idempotency-Key": idempotency_key}
            )
        )
        return MediaJob(
            self._config.provider_id,
            self._operation_id(data),
            self._state(data),
            detail=str(data.get("detail", "")),
            asset_id=request.asset_id,
            output_format=str(data.get("output_format") or request.output_format or ""),
        )

    async def poll_or_resume(self, job: MediaJob) -> MediaJob:
        data = self._json(await self._call("GET", f"/v1/operations/{self._checked(job)}", None))
        return MediaJob(
            job.provider_id,
            job.operation_id,
            self._state(data),
            detail=str(data.get("detail", "")),
            asset_id=job.asset_id,
            output_format=str(data.get("output_format") or job.output_format or ""),
        )

    async def download(self, job: MediaJob) -> MediaArtifact:
        response = await self._call(
            "GET",
            f"/v1/operations/{self._checked(job)}/artifact",
            None,
            max_bytes=ArtifactInspector.MAX_ARTIFACT_BYTES,
        )
        fmt = job.output_format or sorted(self._config.output_formats)[0]
        return MediaArtifact(job.asset_id, job.provider_id, fmt, response.body)

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult:
        return self._inspector.inspect(artifact)

    def _checked(self, job: MediaJob) -> str:
        if not HttpProvider._OPERATION_ID.fullmatch(job.operation_id):
            raise MediaProviderError("the provider returned an operation id that is not a name")
        return job.operation_id

    def _operation_id(self, data: Mapping[str, Any]) -> str:
        operation = data.get("operation_id")
        if not isinstance(operation, str) or not HttpProvider._OPERATION_ID.fullmatch(operation):
            raise MediaProviderError("the provider returned no usable operation id")
        return operation

    @staticmethod
    def _state(data: Mapping[str, Any]) -> MediaJobState:
        try:
            return MediaJobState(str(data.get("state")))
        except ValueError:
            raise MediaProviderError(
                f"the provider reported an unknown state {data.get('state')!r}"
            ) from None

    @staticmethod
    def _json(response: TransportResponse) -> dict[str, Any]:
        try:
            data = json.loads(response.body)
        except ValueError:
            raise MediaProviderError(
                "the provider answered with something that is not JSON"
            ) from None
        if not isinstance(data, dict):
            raise MediaProviderError("the provider answered with something that is not an object")
        return data

    async def _call(
        self,
        method: str,
        path: str,
        body: bytes | None,
        *,
        extra: Mapping[str, str] | None = None,
        max_bytes: int = 1024 * 1024,
    ) -> TransportResponse:
        headers = {"Accept": "application/json, */*", **(extra or {})}
        if body is not None:
            headers["Content-Type"] = "application/json"
        token_env = self._config.token_env
        if token_env is not None:
            token = self._environ(token_env)
            if not token:
                raise MediaProviderError(f"environment variable {token_env} is not set")
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = await self._transport.request(
                method,
                self._config.url + path,
                headers=headers,
                body=body,
                timeout=self._timeout,
                max_bytes=max_bytes,
            )
        except MediaTransportError as error:
            raise MediaProviderUnavailable(f"{self._config.provider_id}: {error}") from None
        if response.status in (408, 425, 429) or response.status >= 500:
            raise MediaProviderUnavailable(f"{self._config.provider_id} answered {response.status}")
        if not 200 <= response.status < 300:
            raise MediaProviderError(f"{self._config.provider_id} answered {response.status}")
        return response
