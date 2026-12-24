# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache lane: concurrent reads share one pipeline, hits come from a memo (ADR-0047 §10).

The memo is coherent only because this lane is the one writer of vibey's cache keys. Two
rules keep it so. A memo entry never outlives the server's own expiry: the `PTTL` read with
each value, less the time the read took. And nothing read around a write is kept: every write
bumps a generation before it starts and again when it ends, a fill is discarded if the
generation moved while its read was in flight, and the key is dropped at both ends (a read
made while a write was backing off would otherwise outlive it).
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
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
from vibey.infrastructure.bootstrap.services.bounded_ttl_memo import BoundedTtlMemo
from vibey.infrastructure.bootstrap.services.interfaces.bounded_ttl_memo_interface import (
    BoundedTtlMemoInterface,
)
from vibey.infrastructure.engine.models.cache_lane_stats import CacheLaneStats
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
    CacheLaneHandlerInterface,
)
from vibey.infrastructure.engine.services.interfaces.pipelined_redis_cache_interface import (
    PipelinedRedisCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)


class CacheLaneHandler(CacheLaneHandlerInterface):
    """One event loop owns it: the batch, the memo and the generation are unlocked."""

    def __init__(
        self,
        *,
        cache: PipelinedRedisCacheInterface,
        settings: SurfacesConfig,
        clock: ClockInterface,
        memo: BoundedTtlMemoInterface[str, str] | None = None,
        writes: SurfaceExecutorInterface | None = None,
        args: SurfaceArgsCodecInterface | None = None,
        catalogue: SurfaceCatalogueInterface | None = None,
        codec: SurfaceProtocolCodecInterface | None = None,
    ) -> None:
        self._cache = cache
        self._settings = settings
        self._clock = clock
        # `is None`, not truthiness: an empty memo has length 0 and so reads as false.
        if memo is None and settings.cache.memo:
            memo = BoundedTtlMemo(settings.cache.memo_max_entries)
        self._memo = memo
        self._writes = writes or SurfaceOperationHandler(
            adapter=cache, settings=settings, clock=clock
        )
        self._args = args or SurfaceArgsCodec()
        self._catalogue = catalogue or SurfaceCatalogue()
        self._codec = codec or SurfaceProtocolCodec()
        self._generation = 0
        self._batch: dict[str, list[asyncio.Future[str | None]]] | None = None
        self._flights: set[asyncio.Task[None]] = set()
        self.reset_stats()

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        if request.surface is not SurfaceName.CACHE:
            raise ValueError(f"the cache lane serves only cache, not {request.surface.value}")
        spec = self._catalogue.get(request.surface, request.operation)
        if spec.operation == SurfaceCatalogue.PING_OPERATION:
            raise ValueError("_ping is answered by the dispatcher, not run on an adapter")
        try:
            kwargs = self._args.from_wire(spec, request.args)
        except MalformedSurfaceMessage as exc:
            return OperationOutcome(
                ReplyStatus.REJECTED,
                detail=self._codec.clip(str(exc)),
                dead_reason=DeadLetterReason.MALFORMED,
                finished_at=self._clock.now(),
            )
        key = str(kwargs["key"])
        if spec.is_read:
            return await self._read(request, key)
        return await self._write(request, key, kwargs.get("value"), kwargs.get("ttl_seconds"))

    def stats(self) -> CacheLaneStats:
        return CacheLaneStats(
            self._hits, self._misses, self._batches, self._batched_reads, self._generation
        )

    def reset_stats(self) -> None:
        self._hits = 0
        self._misses = 0
        self._batches = 0
        self._batched_reads = 0

    async def _read(self, request: SurfaceRequest, key: str) -> OperationOutcome:
        now = self._clock.now()
        if now > request.start_by:
            return OperationOutcome(
                ReplyStatus.EXPIRED,
                detail=f"not started: its start_by {request.start_by.isoformat()} had passed",
                dead_reason=DeadLetterReason.EXPIRED,
                finished_at=now,
            )
        value = None if self._memo is None else self._memo.get(key)
        if value is not None:
            self._hits += 1
            return OperationOutcome(ReplyStatus.OK, result=value, started_at=now, finished_at=now)
        self._misses += 1
        try:
            value = await self._join(key)
        except Exception as exc:
            # A read is never retried (ADR-0047 §8).
            return OperationOutcome(
                ReplyStatus.ERROR,
                detail=self._codec.clip(f"{type(exc).__name__}: {exc}"),
                attempts=1,
                dead_reason=DeadLetterReason.FAILED,
                started_at=now,
                finished_at=self._clock.now(),
            )
        return OperationOutcome(
            ReplyStatus.OK,
            result=value,
            attempts=1,
            started_at=now,
            finished_at=self._clock.now(),
        )

    async def _write(
        self,
        request: SurfaceRequest,
        key: str,
        value: object,
        ttl_seconds: object,
    ) -> OperationOutcome:
        self._invalidate(key)
        mine = self._generation
        sent = self._clock.now()
        try:
            outcome = await self._writes.execute(request)
        finally:
            # A write that overlapped another cannot say which value the server kept.
            alone = self._generation == mine
            self._invalidate(key)
        if outcome.status is ReplyStatus.OK and alone and isinstance(value, str):
            ttl = None if ttl_seconds is None else int(str(ttl_seconds)) - self._since(sent)
            self._remember(key, value, ttl)
        return outcome

    def _join(self, key: str) -> asyncio.Future[str | None]:
        """Wait on the batch this turn of the loop is gathering, starting one if none is."""
        loop = asyncio.get_running_loop()
        batch = self._batch
        if batch is None:
            batch = self._batch = {}
            # No timer: the batch leaves once every read already ready has joined it.
            loop.call_soon(self._flush, batch)
        future: asyncio.Future[str | None] = loop.create_future()
        batch.setdefault(key, []).append(future)
        self._batched_reads += 1
        if len(batch) >= self._settings.read_prefetch:
            self._flush(batch)
        return future

    def _flush(self, batch: dict[str, list[asyncio.Future[str | None]]]) -> None:
        if batch is not self._batch:
            return  # it filled up and has already left
        self._batch = None
        self._batches += 1
        flight = asyncio.get_running_loop().create_task(self._fetch(batch, self._generation))
        self._flights.add(flight)
        flight.add_done_callback(self._flights.discard)

    async def _fetch(
        self, batch: dict[str, list[asyncio.Future[str | None]]], generation: int
    ) -> None:
        sent = self._clock.now()
        try:
            found = await self._cache.get_many_with_ttl(list(batch))
        except Exception as exc:
            for future in (future for futures in batch.values() for future in futures):
                if not future.done():
                    future.set_exception(exc)
            return
        except BaseException:
            # Cancelled with the loop: no reader may be left waiting for this batch.
            for future in (future for futures in batch.values() for future in futures):
                future.cancel()
            raise
        for (key, futures), (value, pttl) in zip(batch.items(), found, strict=True):
            if value is not None and pttl != -2 and generation == self._generation:
                ttl = None if pttl == -1 else pttl / 1000 - self._since(sent)
                self._remember(key, value, ttl)
            for future in futures:
                if not future.done():
                    future.set_result(value)

    def _since(self, sent: datetime) -> float:
        return max(0.0, (self._clock.now() - sent).total_seconds())

    def _invalidate(self, key: str) -> None:
        self._generation += 1
        if self._memo is not None:
            self._memo.delete(key)

    def _remember(self, key: str, value: str, ttl_seconds: float | None) -> None:
        if self._memo is None or len(value.encode()) > self._settings.cache.memo_max_value_bytes:
            return
        self._memo.put(key, value, ttl_seconds=ttl_seconds)
