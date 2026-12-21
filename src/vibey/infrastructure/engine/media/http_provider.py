# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A media provider that speaks the vibey media protocol over HTTP.

The same class is the self-hosted default's real adapter (a model server on the operator's
own hardware, ``external = false``) and the relay to a hosted provider (``external = true``,
``declared_paid`` when it costs anything). The protocol is vibey's, version 1:

    GET  {base}/v1/health                          -> 200 when the server can take work
    POST {base}/v1/generate                        -> {"operation_id", "state"}
         headers: Idempotency-Key; body: modality, prompt, output_format, reference_digests
    GET  {base}/v1/operations/{id}                 -> {"state", "detail", "output_format"}
    GET  {base}/v1/operations/{id}/artifact        -> the file's bytes

State is one of ``pending``, ``running``, ``succeeded``, ``failed``. A server that speaks a
different dialect is fronted by a small translator; nothing in vibey couples to a platform's
native API. The bearer token is read from the environment variable the declaration names
when a request is made and goes nowhere but the ``Authorization`` header: it is not stored,
logged or put in an error. Redirects are never followed, so the token cannot be sent to a
host the operator did not declare.
"""

import asyncio
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from vibey.application.engine.interfaces.media import MediaProviderError, MediaProviderUnavailable
from vibey.domain.engine.config import MediaProviderConfig
from vibey.domain.engine.media import (
    CostEstimate,
    MediaArtifact,
    MediaGenerationRequest,
    MediaJob,
    MediaJobState,
    MediaProviderDescriptor,
    ModerationResult,
)
from vibey.domain.engine.visual import MediaModality
from vibey.infrastructure.engine.media.interfaces.media_interfaces import (
    MediaTransportInterface,
    TransportResponse,
)
from vibey.infrastructure.engine.media.moderation import MAX_ARTIFACT_BYTES, ArtifactInspector

_OPERATION_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
DEFAULT_TIMEOUT_SECONDS = 30.0


class MediaTransportError(OSError):
    """The request never produced a response: refused, timed out, or cut off."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class UrllibMediaTransport:
    """Declared by ``MediaTransportInterface`` above. Blocking urllib on a worker thread, so the
    event loop (and the worker's heartbeat) never waits on a provider."""

    def __init__(self) -> None:
        self._opener = urllib.request.build_opener(_NoRedirect)

    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
    ) -> TransportResponse:
        return await asyncio.to_thread(self._send, method, url, headers, body, timeout, max_bytes)

    def _send(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout: float,
        max_bytes: int,
    ) -> TransportResponse:
        request = urllib.request.Request(url, data=body, method=method, headers=dict(headers))  # noqa: S310 - scheme is validated by MediaConfig
        try:
            with self._opener.open(request, timeout=timeout) as response:  # noqa: S310
                return TransportResponse(response.status, self._read(response, max_bytes))
        except urllib.error.HTTPError as error:
            with error:
                return TransportResponse(error.code, self._read(error, 4096))
        except MediaTransportError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise MediaTransportError(type(error).__name__) from None

    @staticmethod
    def _read(stream: Any, limit: int) -> bytes:
        data: bytes = stream.read(limit + 1)
        if len(data) > limit:
            raise MediaTransportError("response over the size limit")
        return data


class HttpMediaProvider:
    """Declared by ``application/interfaces/media.py::MediaProvider``."""

    def __init__(
        self,
        config: MediaProviderConfig,
        *,
        transport: MediaTransportInterface,
        environ: Callable[[str], str | None],
        inspector: ArtifactInspector | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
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
            max_bytes=MAX_ARTIFACT_BYTES,
        )
        fmt = job.output_format or sorted(self._config.output_formats)[0]
        return MediaArtifact(job.asset_id, job.provider_id, fmt, response.body)

    async def moderate(self, artifact: MediaArtifact) -> ModerationResult:
        return self._inspector.inspect(artifact)

    def _checked(self, job: MediaJob) -> str:
        if not _OPERATION_ID.fullmatch(job.operation_id):
            raise MediaProviderError("the provider returned an operation id that is not a name")
        return job.operation_id

    def _operation_id(self, data: Mapping[str, Any]) -> str:
        operation = data.get("operation_id")
        if not isinstance(operation, str) or not _OPERATION_ID.fullmatch(operation):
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
