# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One validated request, run on its adapter (ADR-0047 §6, §8).

The operation names a method from the catalogue's fixed table, never an attribute taken from a
message. An operation is not started after its `start_by`, is bounded once started, and is
retried only as its idempotency class allows. The outcome claims no more than happened.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from typing import Any

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.interfaces.surface_args_codec_interface import (
    SurfaceArgsCodecInterface,
)
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
    SurfaceProtocolCodecInterface,
)
from vibey.domain.engine.services.surface_args_codec import SurfaceArgsCodec
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.infrastructure.engine.models.failure_verdict import FailureVerdict
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.interfaces.surface_failure_policy_interface import (
    SurfaceFailurePolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_operation_handler_interface import (
    SurfaceOperationHandlerInterface,
)
from vibey.infrastructure.engine.services.surface_failure_policy import SurfaceFailurePolicy


class SurfaceOperationHandler(SurfaceOperationHandlerInterface):
    """Runs a request on one surface's adapter. Holds no state between requests."""

    def __init__(
        self,
        *,
        adapter: object,
        settings: SurfacesConfig,
        clock: ClockInterface,
        policy: SurfaceFailurePolicyInterface | None = None,
        args: SurfaceArgsCodecInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
        codec: SurfaceProtocolCodecInterface | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._adapter = adapter
        self._settings = settings
        self._clock = clock
        self._policy = policy or SurfaceFailurePolicy()
        self._args = args or SurfaceArgsCodec()
        self._catalogue = catalogue or SurfaceCatalogue()
        self._codec = codec or SurfaceProtocolCodec()
        self._sleep = sleep

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        spec = self._catalogue.get(request.surface, request.operation)
        if spec.operation == SurfaceCatalogue.PING_OPERATION:
            raise ValueError("_ping is answered by the dispatcher, not run on an adapter")
        now = self._clock.now()
        if now > request.start_by:
            return OperationOutcome(
                ReplyStatus.EXPIRED,
                detail=f"not started: its start_by {request.start_by.isoformat()} had passed",
                dead_reason=DeadLetterReason.EXPIRED,
                finished_at=now,
            )
        try:
            kwargs = self._args.from_wire(spec, request.args)
        except MalformedSurfaceMessage as exc:
            return OperationOutcome(
                ReplyStatus.REJECTED,
                detail=self._codec.clip(str(exc)),
                dead_reason=DeadLetterReason.MALFORMED,
                finished_at=now,
            )
        if spec.accepts_key:
            kwargs["idempotency_key"] = request.op_id
        method = getattr(self._adapter, spec.operation)
        attempts = 0

        async def attempt(number: int) -> object:
            nonlocal attempts
            attempts = number
            return await self._bounded(method(**kwargs))

        retry = self._policy.retry_for(spec, self._settings, sleep=self._sleep)
        try:
            value = await retry.call(attempt)
        except Exception as exc:
            verdict = self._policy.classify(spec, exc)
            replayed = verdict is not FailureVerdict.NOT_FOUND and await self._already_stored(
                spec, kwargs
            )
            if replayed:
                return OperationOutcome(
                    ReplyStatus.OK,
                    detail="replayed create: the stored value already matches",
                    attempts=attempts,
                    replayed=True,
                    started_at=now,
                    finished_at=self._clock.now(),
                )
            return self._failed(verdict, exc, attempts, now)
        try:
            result = self._args.result_to_wire(spec, value)
        except ValueError as exc:
            # The operation ran, so raising would have it delivered and run again.
            return self._failed(FailureVerdict.PERMANENT, exc, attempts, now)
        return OperationOutcome(
            ReplyStatus.OK,
            result=result,
            attempts=attempts,
            started_at=now,
            finished_at=self._clock.now(),
        )

    async def _bounded(self, call: Awaitable[object]) -> object:
        return await asyncio.wait_for(call, self._settings.operation_timeout_seconds)

    async def _already_stored(self, spec: OperationSpec, kwargs: Mapping[str, Any]) -> bool:
        """Whether a failed `create_config` had in fact stored this value (ADR-0047 §3)."""
        if (spec.surface, spec.operation) != (SurfaceName.CONFIGURATION, "create_config"):
            return False
        get_config = getattr(self._adapter, "get_config")  # noqa: B009 - the adapter is untyped
        try:
            stored = await self._bounded(get_config(kwargs["key"]))
        except Exception:
            return False  # the original failure is the one to report
        return bool(stored == kwargs["value"])

    def _failed(
        self, verdict: FailureVerdict, exc: Exception, attempts: int, started_at: datetime
    ) -> OperationOutcome:
        status, reason = {
            FailureVerdict.NOT_FOUND: (ReplyStatus.NOT_FOUND, None),
            FailureVerdict.OUTCOME_UNKNOWN: (ReplyStatus.PARKED, DeadLetterReason.OUTCOME_UNKNOWN),
            FailureVerdict.RETRY: (ReplyStatus.ERROR, DeadLetterReason.RETRIES_EXHAUSTED),
            FailureVerdict.PERMANENT: (ReplyStatus.ERROR, DeadLetterReason.FAILED),
        }[verdict]
        if verdict is FailureVerdict.NOT_FOUND:
            detail = str(exc)
        elif isinstance(exc, TimeoutError):
            bound = self._settings.operation_timeout_seconds
            detail = f"timed out after {bound}s; it may still apply"
        else:
            detail = f"{type(exc).__name__}: {exc}"
        return OperationOutcome(
            status,
            detail=self._codec.clip(detail),
            attempts=attempts,
            dead_reason=reason,
            started_at=started_at,
            finished_at=self._clock.now(),
        )
